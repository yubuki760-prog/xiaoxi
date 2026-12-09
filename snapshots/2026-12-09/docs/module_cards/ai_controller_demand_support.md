# 模块卡 · core/ai_controller_demand_support

> 源: `core/ai_controller_demand_support.py` · 482 行 · 卡生成于 mtime 1796485437
> 职责: AIController 自由写作、设定变更、题材转变和文件生成辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_genre_shift_resolve_new_genre` L13
- def `_genre_shift_update_task_plan` L30
- def `_genre_shift_propagate_change` L47
- def `_genre_shift_update_setting_cards` L64
- def `_file_gen_write_text` L84
- def `_file_gen_image` L95
- def `_file_gen_video` L134
- def `_file_gen_audio` L162
- def `_file_gen_archive` L193
- def `_file_gen_text_fallback` L206
- def `_file_gen_dispatch` L217
- def `_freeform_fetch_task_plan` L230
- def `_freeform_reparse_demand` L240
- def `_freeform_build_prompt` L258
- def `_freeform_apply_setting_constraints` L273
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_demand_actions_mixin

## 它依赖的 core 模块
- safe_exceptions
- setting_change_propagator
- setting_constraint_enforcer
- user_demand_parser

## 读取的配置键
- `MEDIA_DRAFT_GENERATION_ENABLED`

## 相关测试
- （无，新增功能须补）
