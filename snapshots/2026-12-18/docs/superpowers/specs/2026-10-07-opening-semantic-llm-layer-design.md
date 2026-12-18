# 开篇引擎 LLM 真语义层设计规格(2026-10-07)

> 状态:已获用户批准(用户委托:"后续都按照你的推荐来,不必再次询问")。
> 范围:暂缓项「LLM 真语义层实现」——三层校验之第三层由规则近似升级为 LLM 真语义。
> 本文档是实施计划(`docs/superpowers/plans/`)的唯一设计依据;冲突时以本文为准。

## 1. 背景与目标

**现状(代码实证,规则 15 以代码为准):**
- `core/opening_scorer.py` 三层校验:第一层 `_rule_based_scoring`(confidence 0.7)→ 第二层 `_structure_based_scoring`(0.6)→ 第三层 `_semantic_approx_scoring`(0.4,规则近似,**只出 issues 不出分**)→ `_merge_scores` 融合。
- 第三层注释原文:「语义级评分(LLM 深度分析,此处预留接口)」。开关 `SEMANTIC_LLM_LAYER_ENABLED = False`(任务 6 决策落盘),并被 `tests/test_opening_semantic_gate.py` 锁定。
- 决策注释要求启用前置条件:**补行为测试 + 通过任务式升级评审,不得直接置 True**。本次设计即该评审的履行。
- `check_method` 文档注明取值 `rule_based / hybrid / full_ai`,但实现两处硬编码 `"rule_based"`。
- 唯一消费方:`core/quality_inspector.py::_check_opening_quality_ai` 以"第四层终审"调用 `OpeningScorer().score_opening(...)`(try/except 吞异常,失败记 `special_score_error`),取 total_score/grade/dimensions/issues/suggestions/red_flags 六个键。

**目标:**
1. 新增 `core/opening_semantic_llm.py`,实现 LLM 真语义层(prompt 构造、LLM 调用、输出契约校验)。
2. 开关开启时 LLM **全权接管评分**(7 维维度分完全由 LLM 给出,总分按既有权重重算),前两层转为交叉校验+降级兜底。
3. LLM 失败或开关关闭时,完整回退现行"规则近似"行为,并显式标注降级(规则 6)。
4. `check_method` 语义落地:`full_ai`(LLM 接管)/ `rule_based`(降级或关闭),新增溯源字段 `semantic_layer`。

**非目标(本期不做,见断点暂缓项):**
- `register_strategy` 接入(契约锁定)、开篇成绩并入报告/前端。
- 收编其他 `_call_llm` 散点(task_planner/project_plan_builder/plot_arc_generator 等)。
- 不动 `quality_inspector` 的消费契约与调用方式。

## 2. 关键决策(用户已确认)

| 决策点 | 结论 |
|---|---|
| 职责边界 | LLM 全权接管评分;前两层转为校验+兜底 |
| 失败降级 | 降级到前两层(现行近似融合)+ `note_quiet_fallback` 显式标注留痕 |
| LLM 通道 | `core/llm_utils.py::llm_call`(与 quality_inspector 现有 LLM 深度检查同路;UnifiedLLMCaller 无人接线,本期不走) |
| 启用方式 | 本次评审通过后默认开启(`SEMANTIC_LLM_LAYER_ENABLED = True`),保留开关作为一键回退闸门 |
| 代码结构 | 方案 B:独立模块 `core/opening_semantic_llm.py`,`opening_scorer.py` 只加调用点+融合分支 |
| 总分口径 | LLM 出 7 维维度分,`total_score` 按 `OPENING_SCORE_WEIGHTS` 加权重算,`grade` 按既有阈值表 |

## 3. 架构与数据流

```
OpeningScorer.score_opening(content, chapter_num, volume_num, genre_tags, total_chapters, chapter_outline)
  ├─ 前置守卫(<300 字 固定 40 分 fail;内容过短短路,保持现状,不调 LLM)
  ├─ 第一层 _rule_based_scoring      ─┐
  ├─ 第二层 _structure_based_scoring ─┤ 保留原逻辑,作为交叉校验基线 + 降级兜底
  ├─ 第三层(开关 SEMANTIC_LLM_LAYER_ENABLED):
  │    ├─ 开 → opening_semantic_llm.run_semantic_llm_scoring(...) -> (Optional[Dict], str)
  │    │        ├─ build_semantic_prompt(...)  构造评分 prompt(正文+章号+卷号+genre_tags+总章数+章纲)
  │    │        ├─ llm_utils.llm_call(prompt, temperature=0.2, max_tokens=1200, timeout=60, enforce_json=True)
  │    │        └─ validate_semantic_output(...)  输出契约校验
  │    │             ├─ 通过 → 返回 {"scores","issues","suggestions","red_flags","confidence"}
  │    │             │          → _merge_scores(full_ai 分支):LLM 全权接管 → check_method="full_ai"
  │    │             └─ 异常/超时/非 JSON/契约非法 → 返回 None(不吞错,异常信息随 None 交调用侧)
  │    └─ 关 / 返回 None → _semantic_approx_scoring(现行行为)+ 降级标注
  │                        → check_method="rule_based", semantic_layer="approx"/"disabled"
  └─ _merge_scores(rule_scores, structure_scores, semantic_result, llm_mode)
```

**新增模块 `core/opening_semantic_llm.py` 职责边界(只做三件事):**
1. `build_semantic_prompt(content, chapter_num, volume_num, genre_tags, total_chapters, chapter_outline) -> str`
2. `run_semantic_llm_scoring(...) -> Tuple[Optional[Dict], str]`:调 `llm_utils.llm_call` + 契约校验;**成功返回 `(payload, "")`,失败返回 `(None, reason)`**(不静默吞错,reason 交调用侧做降级标注,保持降级留痕单点)。
3. `validate_semantic_output(payload: Dict) -> Tuple[bool, Optional[Dict], str]`:契约校验与规范化。

**`core/opening_scorer.py` 改动点(仅 4 处,不新增大段逻辑):**
1. 开关 `SEMANTIC_LLM_LAYER_ENABLED` 默认值 False→True,决策注释同步改写为"已通过任务式升级评审(2026-10-07)"。
2. `score_opening` 第三层调用点:按开关分流(真语义/近似)。
3. `_merge_scores` 增加 `full_ai` 融合分支(原近似融合分支原样保留)。
4. 返回结构新增顶层字段 `semantic_layer`(`"llm" / "approx" / "disabled"`),供溯源(规则 12)。

## 4. LLM 输出契约

```json
{
  "scores": {
    "hook_strength": 78, "reader_cognition": 70, "structure_completeness": 82,
    "info_dump_control": 75, "no_middle_feeling": 80,
    "cliffhanger_quality": 68, "genre_fit": 72
  },
  "issues": ["第2段信息倾泻过重,建议拆散到情节中"],
  "suggestions": ["开场三段内抛出第一个冲突"],
  "red_flags": ["开篇即说明书式世界观介绍"],
  "confidence": 0.6
}
```

**校验规则(`validate_semantic_output`,失败即整体降级):**
- `scores` 必须含全部 7 维(`hook_strength/reader_cognition/structure_completeness/info_dump_control/no_middle_feeling/cliffhanger_quality/genre_fit`,与 `OPENING_SCORE_WEIGHTS` 键集一致)。
- 维度值必须是数值;**缺维或非数值 → 校验失败降级**;数值越界 → clamp 到 [0, 100] 并放行(不降级)。
- `issues` / `suggestions` / `red_flags` 必须是列表且元素均为字符串;非法 → 校验失败降级;允许为空列表。
- `confidence` 缺失 → 默认 0.5;非数值 → 校验失败降级。
- prompt 中明确要求 LLM 只输出 JSON、不输出解释文字(`enforce_json=True` 双保险)。

## 5. 融合规则(`_merge_scores` 的 `full_ai` 分支)

- `dimensions` = LLM 7 维分(直接采用,不与前两层加权混合——"全权接管")。
- `total_score` = Σ(维度分 × `OPENING_SCORE_WEIGHTS`)归一后加权,与现行 `_rule_based_scoring` 总分口径完全一致(避免两套总分算法,规则 14)。
- `grade` = 按 `OPENING_SCORE_THRESHOLDS` 既有阈值表判定,不采信 LLM 自报评级。
- `issues` = LLM issues **+ 交叉校验标注**:对每个维度,取前两层该维度融合分(缺失时 `_get_default_score`),若 |LLM 分 − 前两层分| > 15 → 追加「⚠️ 维度 {name} 语义层与规则层偏差 {n} 分」。**只标注,不改分**(前两层的"校验"角色由此体现)。
- `suggestions` / `red_flags` = LLM 给出非空则用 LLM 的;为空则回填规则层对应结果(与现行近似融合的回填策略一致)。
- `check_method` = `"full_ai"`;`semantic_layer` = `"llm"`。
- 第三层 confidence 取 LLM `confidence`,参与现行加权公式(与近似层 0.4 的位置相同)。

## 6. 降级与错误处理(规则 6/13)

| 场景 | 行为 | 标注 |
|---|---|---|
| 开关关闭 | 完整现行行为:`_semantic_approx_scoring` 近似融合,`check_method="rule_based"`,零行为变化 | `semantic_layer="disabled"`;不调 LLM(可断言) |
| LLM 异常/超时/返回非 JSON | 近似融合兜底,`check_method="rule_based"` | `semantic_layer="approx"`;issues 首位注入「⚠️ LLM 真语义层降级(reason)」;`note_quiet_fallback("opening_scorer.semantic_llm", exc, hint="...")` 显式留痕 |
| 契约非法(缺维/类型错) | 同上降级 | 同上,reason=校验失败原因 |
| <300 字前置守卫 | 固定 40 分 fail,不进三层、不调 LLM | 不算降级,不留痕 |
| score_opening 任意未预期异常 | 维持消费方 quality_inspector 现有 try/except 兜底契约不变 | 不新增吞错点 |

**降级留痕单点原则:** `run_semantic_llm_scoring` 内部只捕获并返回失败原因,**唯一** `note_quiet_fallback` 调用点在 `opening_scorer` 第三层降级分支,避免多点留痕互相覆盖。

**性能约束:** `llm_call(temperature=0.2, max_tokens=1200, timeout=60)`;失败快降级,不允许重试风暴(`llm_call` 自带重试语义,不叠加外层重试)。

## 7. 测试计划(TDD 红相先行)

| 测试文件 | 用例 | 锁定内容 |
|---|---|---|
| `tests/test_opening_semantic_llm.py`(模块级 13 条) | prompt 构造/契约校验/调用收口 | 7 维契约、越界 clamp、confidence 缺省、失败返回 `(None, reason)` 不留痕 |
| `tests/test_opening_semantic_llm.py`(集成 7 条) | 接管/总分口径/异常降级/非法输出/关闸/交叉校验/短文守卫 | `check_method="full_ai"`、加权重算总分、降级标注+留痕(豁免标记 `allow_quiet_fallback`)、关闸不调 LLM、偏差>15 标注、守卫跳 LLM |
| `tests/test_opening_semantic_gate.py`(修订 3 条) | 默认 True/布尔闸门/决策注释 | 开关语义与降级保障可溯 |
| `tests/test_opening_version_registry.py`(修订 5 条) | 三模块 MODULE_VERSION+registry 双源同源 | 单边修改必红 |

## 8. 交付约束

- `MODULE_VERSION` 双处升 `2.1.0`、新模块 `1.0.0`,`version_registry` 种子登记(只读文件走解锁-改-恢复流程)。
- `score_opening` 对外签名不动;`quality_inspector` 六键契约(total_score/dimensions/issues/suggestions/red_flags/grade)不破坏,仅新增溯源字段。
- 全量影响面回归绿;交接文档/断点/review 落盘。

## 9. 验收标准

1. 20+3+5 条测试全绿,兜底监工零未豁免触发。
2. `semantic_layer` 覆盖全部出口(llm/approx/disabled 三值),降级必带原因标注。
3. 降级留痕单点:`note_quiet_fallback("opening_scorer.semantic_llm", ...)` 为全链路唯一调用点。
4. 关闸路径与旧行为零差异(集成测试断言)。
5. 版本双源同源,`version_registry.py` 改后恢复只读。
