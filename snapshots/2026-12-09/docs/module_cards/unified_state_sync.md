# 模块卡 · core/unified_state_sync

> 源: `core/unified_state_sync.py` · 849 行 · 卡生成于 mtime 1796390639
> 职责: 统一状态同步总线 (Unified State Sync Bus)。

## 入口符号（行号定位用，禁止整读源码）
- class `TimelineEvent` L57
- class `SubscriberInfo` L74
- class `UnifiedStateSync` L86
- def `get_unified_state_sync` L803
- def `sync_project_id` L826

## 调用方（谁 import 它）
- ai_controller
- ai_controller_component_init_mixin
- ai_controller_writing_entry_mixin
- project_state_manager

## 它依赖的 core 模块
- authoritative_path_engine
- log_compat
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_psm_command_service.py
- tests/test_state_sync_boundaries.py
