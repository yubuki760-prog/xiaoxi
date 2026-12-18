# 模块卡 · core/ai_controller_history_state_support

> 源: `core/ai_controller_history_state_support.py` · 256 行 · 卡生成于 mtime 1797189970
> 职责: AIController 对话历史与世界状态持久化的无状态辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_migrate_legacy_topics` L14
- def `_fill_role_state_defaults` L25
- def `_load_old_world_state` L31
- def `_merge_world_state_defaults` L49
- def `_restore_history_if_empty` L72
- def `_sync_topic_consistency` L93
- def `_load_conv_history_ensure_manager` L124
- def `_load_conv_history_via_sqlite` L145
- def `_load_conv_history_via_json` L171
- def `_load_state_files_cache_probe` L187
- def `_load_state_files_read_conflict` L207
- def `_load_state_files_read_thinking_log` L226
- def `_load_state_files_cache_store` L243

## 调用方（谁 import 它）
- ai_controller
- ai_controller_history_state_mixin

## 它依赖的 core 模块
- fallback_trace
- safe_exceptions

## 读取的配置键
- `CHAR_FILE`
- `CONFLICT_FILE`
- `STATE_DIR`
- `THINKING_LOG_FILE`
- `THOUGHT_LOG_FILE`
- `WORLD_FILE`

## 相关测试
- tests/test_history_state_support_integrity.py
