# 模块卡 · core/unified_message_store

> 源: `core/unified_message_store.py` · 675 行 · 卡生成于 mtime 1797415473
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `MessageType` L30
- class `_InvalidDatabaseHeader` L98
- class `UnifiedMessageStore` L138
- def `_message_text` L61
- def `classify_message` L65
- def `_validate_database_header` L102
- def `_valid_history_rows` L116
- def `_normalize_limit` L130

## 调用方（谁 import 它）
- topic_manager

## 它依赖的 core 模块
- log_compat
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_unified_message_store_input_resilience.py
