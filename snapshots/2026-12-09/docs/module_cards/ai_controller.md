# 模块卡 · core/ai_controller

> 源: `core/ai_controller.py` · 1381 行 · 卡生成于 mtime 1796626863
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `AIController` L497
- def `_f_e_dead_zone_archive` L1348

## 调用方（谁 import 它）
- ai_controller_spec_extraction_mixin
- gui
- tests.test_p2_back_stage
- writing_cli

## 它依赖的 core 模块
- action_executor
- ai_controller_capability_gap_mixin
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_support
- ai_controller_chat_actions_mixin
- ai_controller_chat_error_support
- ai_controller_chat_support
- ai_controller_component_init_mixin
- ai_controller_creation_compat_mixin
- ai_controller_creation_helpers

## 读取的配置键
- `MAX_THINKING_LOG_ENTRIES`
- `STATE_DIR`
- `THINKING_LOG_FILE`
- `THOUGHT_LOG_FILE`

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_ai_controller_arc_routing.py
- tests/test_ai_controller_capability_routing.py
- tests/test_ai_controller_helper_extraction.py
- tests/test_architecture_characterization.py
