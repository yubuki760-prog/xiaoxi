# 断点记录：2026-10-07 开篇引擎升级

> 断点纪律（规则 5）：每任务完成后更新本文件；中断续接时先读本文件 + `docs/opening_engine_handoff.md` + 升级计划。

## 执行状态

- [x] 任务 1 交接文档补全（断链清单/决策表/续接要点/修悬空引用）
- [x] 任务 2 版本硬编码登记（MODULE_VERSION + registry 种子 + 测试）
- [x] 任务 3 终审→重写闭环（活区注入 helpers mixin + 测试，见任务 3 完成记录）
- [x] 任务 4 兜底显式标注（plot_arc_generator + chapter_generator hint + 测试，见任务 4 完成记录）
- [x] 任务 5 零调用 API 处置（5a-5d + 测试，见任务 5 完成记录）
- [x] 任务6 语义层决策落盘（SEMANTIC 开关 + 测试）
- [x] 任务7 断点/review 落盘 + 影响面验收 + 回顾闭环（review=reviews/2026-10-07-opening-engine-upgrade-review.md，结论：第 1 轮即关闭本期）

**🎉 本期关闭（2026-10-07）：影响面 42 点全绿，回顾结论已落盘，5 个只读文件全部恢复 ReadOnly。**

## 改动清单

| 任务 | 文件 | 改动 | 状态 |
|---|---|---|---|
| 1 | `docs/opening_engine_handoff.md` | 文件地图行更新为"7 任务，2026-10-07 执行中"；文末追加断链清单(10 条)/处置决策表(5 条)/续接要点(4 条) | 完成 |
| 2 | `core/opening_chapter_engine.py`、`core/opening_scorer.py`、`core/version_registry.py`、`tests/test_opening_version_registry.py` | MODULE_VERSION + 标准版本标记块 + registry 种子 2 条 + 测试 4 条 | 完成 |
| 3 | `core/ai_controller_helpers.py`、`tests/test_opening_rewrite_loop.py`、`core/ai_controller.py`（注入后已回滚） | mixin 活区新增 `_collect_opening_special_feedback`/`_build_chapter_rewrite_feedback` + `_generate_chapters_batch` 收口调用；测试 5 条 | 完成 |
| 4 | `core/plot_arc_generator.py`、`core/chapter_generator.py`、`tests/test_opening_fallback_marking.py` | `_build_retention_guidance_for_arc` 兜底文案加「【兜底·通用留存原则】」标注+注释；chapter_generator 两处 `note_quiet_fallback` hint 补「【兜底】」前缀；测试 3 条 | 完成 |
| 5 | `core/opening_chapter_engine.py`、`core/chapter_generator.py`、`tests/test_opening_api_disposition.py` | 5a framework 接入 checklist（3 锚点）；5b `_build_chapter_prompt` 挂 `elif chapter_num==2` 衔接块；5c 弃用标注；5d 契约锁定标注；测试 7 条 | 完成 |
| 6 | `core/opening_scorer.py`、`tests/test_opening_semantic_gate.py` | SEMANTIC_LLM_LAYER_ENABLED=False 开关 + 3 行决策注释（插于标准版本标记块后）；测试 2 条（默认关闭 + 决策留档） | 完成 |

## .bak 备份清单

（每既有 core 文件首次改动前备份，后续改动复用不覆盖）

- `core/ai_controller.py.bak`（任务 3 备份 678712 字节；已用于完整回滚死区注入，改动前后净差异为 0）

## 未完成项 / 续接注意

1. ⚠️ **死区红线（任务 3 实锤）**：`core/ai_controller.py` 后半部分 `_fast_extract_explicit_spec`（L6254 起至文件尾）是**死区**——几十个同名 def（`_extract_rewrite_feedback`/`_generate_live_rewrite_feedback`/`__getattr__` 副本等）全是死代码，类体止于 ~L6252。该文件 `__getattr__` 内有死区警示原文。**严禁在死区修 bug/加功能**（规则 8）；重写反馈的活路径在 `core/ai_controller_helpers.py` mixin。
2. 任务 5b 的 elif 挂在 chapter_generator._build_chapter_prompt 的**第二个**开篇块（`if chapter_num is not None and chapter_num <= 1:`）上；严禁改 ai_controller.py:9896 的同名方法（该方法也在死区内，更不可碰）。
3. 测试文件 docstring/关键注释必须带 🌟 与「打地鼠」标注。
4. 影响面测试集（任务 7 验收）：`C:\ExampleProject\.runtime\python311_full\python.exe -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py tests/test_opening_version_registry.py tests/test_opening_rewrite_loop.py tests/test_opening_fallback_marking.py tests/test_opening_api_disposition.py tests/test_opening_semantic_gate.py -q`
5. **只读恢复清单（规则 21，任务 7 必须全部恢复 ReadOnly 并留说明）**：已解锁 5 个文件——`core/opening_chapter_engine.py`、`core/version_registry.py`（任务 2）、`core/ai_controller.py`（任务 3，已回滚净无改动）、`core/chapter_generator.py`（任务 4 实际解锁并改动 2 处 hint 文案，任务 5b 还要挂 elif）、`core/ai_controller_helpers.py`（任务 3）。其中 `core/ai_controller.py` 已回滚，任务 7 时确认无后续改动即可直接恢复。

## 暂缓项（本期决策不做，需新起升级计划）

- LLM 真语义层实现（决策：预留 + 默认关闭，见任务 6 的 `SEMANTIC_LLM_LAYER_ENABLED` 与决策注释）
- `register_strategy` 风格适配接入（决策：契约锁定，待需求出现走任务式升级）
- 开篇成绩并入综合报告/前端展示（建议新 issue，不在本期）

---

## 任务 2 完成记录（2026-10-07）

- 落地：`core/opening_chapter_engine.py` MODULE_VERSION=2.1.0、`core/opening_scorer.py` MODULE_VERSION=2.0.0（字面量+注释，测试锁定）；`core/version_registry.py` `authoritative_engine_seeds()` 追加 2 条种子（注意：dataclass 字段是 `module_name` 非 `description`，计划种子代码已按真实字段修正）。
- 新测试 `tests/test_opening_version_registry.py` 4 条全绿；合并 25 条全绿（`py_verify.log` 25 点 [100%]，exit 0）。
- **自引入回归修复（规则9）**：registry 新增条目后版本一致性扫描报"2 个缺少标记"（opening_chapter_engine/opening_scorer）——扫描器认 `__version__` 标准块而非 MODULE_VERSION。已补标准标记块（`__version__/__author__/__date__/__layer__/__status__`）到两文件，与 MODULE_VERSION 并存。复验：0 缺少标记。
- **剩余 4 个"不匹配"为既有问题、非本次引入**（config_governance_engine / module_integrity_governance_engine / regression_asset_contract_engine / xiaoxi_engine，registry 1.39.13 vs 文件 1.39.12，2026-10-08 别人提前登记），不动（打地鼠红线），留待后续维护。
- **只读解锁（规则21）**：`core/opening_chapter_engine.py`、`core/version_registry.py` 原为 ReadOnly，已申请解锁以完成修改。**任务 7 完工时必须恢复这两文件 ReadOnly 并留说明**（任务 5 还要改 opening_chapter_engine，故推迟到任务 7 统一恢复）。
- 测试解释器（重要）：项目测试必须用 `C:\ExampleProject\.runtime\python311_full\python.exe -m pytest`（环境默认 python 无 pytest）。

---

## 任务 3 完成记录（2026-10-07）

- **死区发现（本次最大关键，已固化到续接注意第 1 条）**：`core/ai_controller.py` 的 `_fast_extract_explicit_spec`（顶层函数 L6254-11440）内部全是死代码（几十个 def 含 `_extract_rewrite_feedback`/`_generate_live_rewrite_feedback`/`__getattr__` 副本），`class AIController` 类体止于 ~L6252（85 个方法成员）。首轮注入误落死区（4 处），测试报 `AttributeError: 'AIController' object has no attribute ...` 暴露后，用 AST 脚本（`ast_scope.py`/`ast_outline.py`/`indent_check.py`）实锤结构，**已用 .bak 完整回滚**（diff 确认净差异为 0），死区一字未留改动（规则 8 严禁架构级修复 + 文件内 `__getattr__` 死区警示原文）。
- **活区落地**：重写反馈的生产调用链是 mixin `core/ai_controller_helpers.py` 的 `_generate_chapters_batch`（原 L471-477，hasattr 分支+降级纯 issues 拼接）。改为统一收口：mixin 新增 `_collect_opening_special_feedback`（红旗>建议，各最多 3 条，带【开篇终审·红旗/建议】来源标注）+ `_build_chapter_rewrite_feedback`（主/降级两条路径统一追加开篇专项，杜绝"降级丢专项"缺口），`_generate_chapters_batch` 调用点替换为 `feedback = self._build_chapter_rewrite_feedback(inspection)`。
- **测试**：`tests/test_opening_rewrite_loop.py` 重写为 5 条（收集顺序/空数据/降级路径注入/主路径注入/调用点防删源码断言），🌟+打地鼠标注齐全，**5 条全绿**（`py_verify.log` [100%]，exit 0）。
- **只读解锁（规则21，累计 5 个）**：新增 `core/ai_controller.py`（已回滚净无改动）、`core/chapter_generator.py`（预解锁未改动，任务 5b 用）、`core/ai_controller_helpers.py`（本次净改动）。全部任务 7 恢复 ReadOnly 并留说明。

---

## 任务 4 完成记录（2026-10-07）

- **兜底显式标注（规则6）**：`core/plot_arc_generator.py` 的 `_build_retention_guidance_for_arc` 非开篇弧走通用留存原则是设计行为，其 return 文案首行改为「【兜底·通用留存原则（非开篇弧·非故障）】」，并补注释行说明标注契约（便于溯源）。
- **chapter_generator hint 标注**：两处 `note_quiet_fallback` 的 hint 文案（L2188 iron_rules、L2212 opening_guidance）补「【兜底】」前缀；不新增逻辑、不改行为，仅确保 hint 文案含"兜底"字样（规则6 溯源）。**该文件任务 4 实际解锁并改动**（此前记录的"任务 3 预解锁"不实——当时编辑被只读拦截，本轮重新解锁后才改入）。
- **测试**：新测试 `tests/test_opening_fallback_marking.py` 3 条——正常开篇章禁触兜底 / 非开篇弧兜底必须带标注 / 故障兜底路径标注（挂 `@pytest.mark.allow_quiet_fallback(reason=...)` 豁免，因该用例主动触发引擎异常）。🌟+打地鼠标注齐全。
- **复跑**：`test_opening_fallback_marking.py + test_opening_chapter_integration.py + test_plot_arc_flexibility.py` 共 24 点全绿（`task4_rerun.log` [100%]，exit 0）；chapter_generator.py py_compile 通过。

---

## 任务 5 完成记录（2026-10-07）

- **TDD 红相先行**：`tests/test_opening_api_disposition.py` 7 条先落盘跑红（`task5_red.log`：4 红=5a×2/5b/5c 弃用标注；3 绿=权重一致/契约锁定/第3章不外溢，基线正确），实现后 7 条全绿。
- **5a 接入 `get_opening_checklist`**：`build_outline_opening_framework` 三锚点——非开篇卷返回字典加 `"checklist": ""`；第 1 卷 return 前计算 `_chk_text` 并入键；`format_outline_opening_guidance` 质量底线段后渲染「▶ 开篇自检清单」。**计划偏差（规则15 以代码为准）**：计划注释称"checklist 是字符串列表"与实测不符——实际返回 `分类 -> {name, items, min_required}` 字典；已按真实结构渲染为字符串（非开篇时 `{}`），测试契约（渲染后字符串）不变。
- **5b 接入 `get_opening_transition_guidance`**：`chapter_generator._build_chapter_prompt` 第二个开篇块挂 `elif chapter_num == 2:`（缩进按文件实况 8 空格级，计划片段 +4 缩进不适用），失败走 `note_quiet_fallback`（hint=「【兜底·显式标注】…」）；严禁触碰的 ai_controller.py:9896 同名方法未动（死区）。
- **5c/5d**：`get_opening_score_checklist` docstring 追加【弃用标注】（权重事实源=OPENING_SCORE_WEIGHTS）；`register_strategy` docstring 追加【契约锁定·未接入】。
- **复跑**：`test_opening_api_disposition.py + test_opening_chapter_integration.py + test_plot_arc_flexibility.py` 共 28 点全绿（`task5_green.log` [100%]，exit 0）；两文件 py_compile 通过。
- **只读解锁（规则21，无新增文件）**：`core/opening_chapter_engine.py` 本轮实际重新解锁（任务 2 的解锁未持久），改动后列入任务 7 恢复清单（本就已在清单内）。

## 任务 6 完成记录（2026-10-07）

- **决策落盘**：`core/opening_scorer.py` 标准版本标记块后插入 `SEMANTIC_LLM_LAYER_ENABLED = False` + 3 行决策注释（保留预留、默认关闭、不实现；启用前置=补行为测试+任务式升级评审）；不改任何校验逻辑（预留层未接线，符合规则13 禁带病启用）。
- **测试新增**：`tests/test_opening_semantic_gate.py` 2 条（默认关闭断言 + inspect 源码断言决策注释含「预留」），docstring 带 🌟/打地鼠标注。
- **复跑**：`test_opening_semantic_gate.py + test_opening_chapter_integration.py` 共 13 点全绿（`task6_test.log` [100%]，exit 0；4 个版本告警为既有 1.39.12/1.39.13 范围外）。
- **只读解锁（规则21）**：`core/opening_scorer.py` 任务 2 起即为非只读（不在恢复清单），无需新增解锁。

## 任务 7 完成记录（2026-10-07）

- **影响面验收（规则22）**：7 个受影响测试文件共 **42 点全绿**（`task7_impact.log` [100%]，exit 0；唯一告警=4 个既有版本不一致，改动前已存在，范围外不动）。
- **回顾闭环（规则17/18）**：`docs/superpowers/plans/reviews/2026-10-07-opening-engine-upgrade-review.md` 落盘——6 项目标逐项核验到位、无新增兜底触发（allow_quiet_fallback 仅任务 4 主动触发用例）、死区零触碰；**第 1 轮即关闭本期**（3 轮上限未触及）。
- **只读恢复（规则21）**：5 个解锁文件全部恢复 `ReadOnly=True`——`core/opening_chapter_engine.py`（任务 2/5 改动）、`core/version_registry.py`（任务 2 改动）、`core/ai_controller.py`（任务 3 已回滚，哈希与 .bak 一致=净无改动）、`core/chapter_generator.py`（任务 4/5 改动）、`core/ai_controller_helpers.py`（任务 3 改动）。**恢复说明**：各文件本轮改动均为计划内目标改动且测试全绿，恢复只读前无遗留未落盘修改；`core/opening_scorer.py`、`core/plot_arc_generator.py`、`tests/*` 原本非只读，不入本清单。
- **交付物**：改动清单表 6 行 + 新测试 5 文件（version_registry 4 条 / rewrite_loop 5 条 / fallback_marking 3 条 / api_disposition 7 条 / semantic_gate 2 条）+ 交接文档补全 + 本断点 + review。
