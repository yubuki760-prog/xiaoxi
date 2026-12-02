# 开篇引擎升级回顾（2026-10-07）

## 修复是否到位（6 项目标逐项对照计划 Goal 核验）

- [x] **任务1 交接文档补全**：`docs/opening_engine_handoff.md` 补断链清单/处置决策表/续接要点，悬空引用已修正（断点文件「任务 1 完成记录」有据）。
- [x] **任务2 版本硬编码登记**：`core/opening_chapter_engine.py` MODULE_VERSION=2.1.0、`core/opening_scorer.py` MODULE_VERSION=2.0.0（+标准版本标记块）、`core/version_registry.py` 种子 2 条、`tests/test_opening_version_registry.py` 4 条；自引入回归（缺标记块触发告警）当场修复；`version_sync` 扫描=0 未注册/0 缺标记（4 个既有 1.39.12 vs 1.39.13 不一致属范围外）。
- [x] **任务3 终审→重写闭环**：死区注入 AST 实锤后 .bak 整文件回滚（净差异 0），改在 `core/ai_controller_helpers.py` mixin 活区落地 `_collect_opening_special_feedback`/`_build_chapter_rewrite_feedback` + `_generate_chapters_batch` 收口；`tests/test_opening_rewrite_loop.py` 5 条全绿。
- [x] **任务4 兜底显式标注**：`core/plot_arc_generator.py` 兜底文案加「【兜底·通用留存原则】」+注释；`core/chapter_generator.py` 两处 `note_quiet_fallback` hint 补「【兜底】」前缀；`tests/test_opening_fallback_marking.py` 3 条全绿（主动触发用例挂 allow_quiet_fallback 豁免）。
- [x] **任务5 零调用 API 处置**：5a `build_outline_opening_framework` 三锚点接入 `get_opening_checklist`（含 format 渲染）、5b `elif chapter_num==2` 衔接块接入 `get_opening_transition_guidance`、5c/5d docstring 弃用/契约标注；`tests/test_opening_api_disposition.py` 7 条全绿；计划偏差（checklist 实为字典非字符串列表）按规则15 以代码为准并记录。
- [x] **任务6 语义层决策落盘**：`core/opening_scorer.py` `SEMANTIC_LLM_LAYER_ENABLED=False` + 决策注释（保留预留、默认关闭、不实现）；`tests/test_opening_semantic_gate.py` 2 条全绿；未改任何校验逻辑。

## 是否引入新问题

- [x] **影响面测试集全绿**：`test_opening_chapter_integration + test_plot_arc_flexibility + test_opening_version_registry + test_opening_rewrite_loop + test_opening_fallback_marking + test_opening_api_disposition + test_opening_semantic_gate` 共 42 点全部通过（`task7_impact.log` [100%]，exit 0；唯一告警=4 个既有版本不一致，改动前已存在）。
- [x] **无新增兜底触发**：allow_quiet_fallback 豁免仅出现在任务 4 主动触发兜底的用例（test_opening_fallback_marking），其余新增测试零豁免全绿，说明改动未引入静默降级。
- [x] **死区零触碰**：`core/ai_controller.py` 仅任务 3 误注入后已完整回滚（.bak 净差异 0），后续任务 4/5 均未触碰；`ai_controller.py:9896` 死区同名 `_build_chapter_prompt` 未动。
- [x] **无新 bug**：任务 3/4/5/6 各自复跑 + 影响面 42 点全绿，且测试带 🌟/打地鼠标注防移除回归。

## 遗留与下轮

- 暂缓项见断点文件「暂缓项」节：LLM 真语义层实现、`register_strategy` 接入、开篇成绩并入综合报告/前端展示。
- 需要新的升级计划时新起文档，禁止在本计划上打补丁。

## 结论

- [x] **关闭本期**（第 1 轮回顾即全部到位，无需进入第 2 轮；规则18 上限 3 轮未触及）。
