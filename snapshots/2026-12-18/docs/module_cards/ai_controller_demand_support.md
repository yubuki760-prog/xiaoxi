# 模块卡 · core/ai_controller_demand_support

> 源: `core/ai_controller_demand_support.py` · 575 行 · 卡生成于 mtime 1797517342
> 职责: AIController 自由写作、设定变更、题材转变和文件生成辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_genre_shift_resolve_new_genre` L15
- def `_genre_shift_update_task_plan` L32
- def `_genre_shift_propagate_change` L72
- def `_genre_shift_update_setting_cards` L93
- def `_file_gen_write_text` L117
- def `_file_gen_image` L128
- def `_file_gen_video` L167
- def `_file_gen_audio` L195
- def `_file_gen_archive` L226
- def `_file_gen_text_fallback` L239
- def `_file_gen_dispatch` L250
- def `_freeform_fetch_task_plan` L263
- def `_freeform_reparse_demand` L273
- def `_freeform_build_prompt` L291
- def `_freeform_apply_setting_constraints` L306
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_demand_action_results
- ai_controller_demand_actions_mixin

## 它依赖的 core 模块
- freeform_task_models
- safe_exceptions
- setting_change_propagator
- setting_constraint_enforcer
- setting_mutation_planning_fields
- setting_mutation_service
- user_demand_parser

## 读取的配置键
- `MEDIA_DRAFT_GENERATION_ENABLED`

## 相关测试
- tests/test_freeform_writing_task_contract.py
- tests/test_genre_shift_outcome_contract.py
- tests/test_legacy_setting_propagation_safety.py
