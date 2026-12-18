# 断点：开篇 LLM 真语义层实现（2026-10-07 二期）

状态：**5/5 块全部完成，影响面 54 点全绿**。规格：`docs/superpowers/specs/2026-10-07-opening-semantic-llm-layer-design.md`（用户已批准，唯一设计依据）。

## 完成记录

| 块 | 内容 | 落点 | 测试 |
| --- | --- | --- | --- |
| 1 | 模块级红相→实现 | `core/opening_semantic_llm.py`（新，MODULE_VERSION 1.0.0）+ `tests/test_opening_semantic_llm.py` 模块级 13 条 | 13 绿 |
| 2 | score_opening 集成红相→4 处改动 | `core/opening_scorer.py`（开关/第三层分流/`_merge_full_ai`/溯源字段） | 集成 7 条，合计 20 绿 |
| 3 | 闸门测试重写 | `tests/test_opening_semantic_gate.py` 3 条（默认 True+闸门存在+决策注释） | 23 绿 |
| 4 | 版本登记 | `opening_scorer` MODULE_VERSION/`__version__` 双处 2.0.0→2.1.0；`core/version_registry.py` 种子升级+新增 `opening_semantic_llm` 1.0.0 种子 | 5 绿 |
| 5 | 文档+回归 | 交接文档断链 #8 闭环标注、本断点、review 落盘 | 影响面 54 绿 |

## 关键决策（均已按用户「按推荐推进」授权执行）

1. **LLM 全权接管**：开关开启时 7 维维度分完全由 LLM 给出，`total_score` 按 `OPENING_SCORE_WEIGHTS` 从 LLM 维度分换算重算（`int(round(clamp(raw)/100*weight))`，与规则近似路径同口径），grade 按阈值表；`check_method="full_ai"`。
2. **前两层转校验+兜底**：交叉校验 |LLM 归一分 − 前两层融合归一分| > 15 → issues 注「⚠️ 维度 X 语义层与规则层偏差 N 分」，**只标注不改分**。
3. **降级留痕单点**：`opening_semantic_llm.py` 严禁调 `note_quiet_fallback`，失败只返回 `(None, reason)`；唯一留痕点在 `opening_scorer` 降级分支（issues 首位「⚠️ LLM 真语义层降级(原因)」+ `note_quiet_fallback("opening_scorer.semantic_llm", hint=...)`）。
4. **semantic_layer 溯源**（规则 12）：所有出口带 `"llm"`(接管) / `"approx"`(降级) / `"disabled"`(关闸或前置守卫)。
5. **开关语义**：`SEMANTIC_LLM_LAYER_ENABLED = True` 默认启用（二期实现后修订锁定测试）；置 False = 纯规则近似旧行为零变化（行为闸门）。
6. **LLM 通道**：`core/llm_utils.llm_call`（项目实际在用的入口，quality_inspector 同款）；`UnifiedLLMCaller` 无人接线，不采用。
7. **契约**：`{"scores": {7维 0-100}, "issues": [], "suggestions": [], "red_flags": [], "confidence"}`；缺维/非数值/列表非字符串 → 降级；越界 clamp；confidence 缺省 0.5。temperature 0.2 / max_tokens 1200 / timeout 60s / enforce_json=True。

## 计划偏差

- 无实质偏差。用户指令「拆分开来逐个实现」→ 按 5 小块推进，每块独立测试转绿再进下一块（符合 TDD 铁律）。
- 测试文件名勘误：`tests/test_opening_scorer.py` 不存在（评分相关测试在 `test_opening_semantic_*` 等文件），影响面回归已按实际文件清单执行。

## 续接要点（剩余暂缓项，需新起计划）

1. `register_strategy` 接入（未动，范围外）。
2. 开篇成绩并入报告输出（未动，范围外）。
3. （挂起）`core/__init__.py` `version=SYSTEM_VERSION` → 硬编码，等并行改动停手。
4. LLM 真语义层的线上实效观察：首跑若发现 prompt 口径偏差，迭代 `build_semantic_prompt` 即可，不动评分主干（方案 B 的既定收益）。

## 规则 21 只读恢复记录

`core/version_registry.py` 改动走「解锁→改→恢复」：`IsReadOnly` 现为 `True`（已恢复，实测确认）。
