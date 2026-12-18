# 模块卡 · core/topic_json_backend

> 源: `core/topic_json_backend.py` · 161 行 · 卡生成于 mtime 1797528184
> 职责: 话题 JSON 持久化后端与路径净化。

## 入口符号（行号定位用，禁止整读源码）
- class `_JSONTopicBackend` L60
- def `_storage_dir` L19
- def `sanitize_path_component` L34
- def `_knowledge_base_dir` L46

## 调用方（谁 import 它）
- topic_manager

## 它依赖的 core 模块
- paths
- topic_history_migration

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
