# 模块卡 · core/safe_io

> 源: `core/safe_io.py` · 975 行 · 卡生成于 mtime 1791969367
> 职责: 安全 I/O 子系统 V2 —— 全面防护路径遍历、数据损坏与并发冲突。

## 入口符号（行号定位用，禁止整读源码）
- class `SafePath` L356
- class `SafeFileWriter` L529
- class `SafeDirectory` L646
- class `FileLock` L769
- def `sanitize_path_component` L68
- def `_ensure_parent_dir` L107
- def `_atomic_rename` L115
- def `_calculate_checksum` L123
- def `safe_dump_json` L138
- def `safe_load_json` L267
- def `_cleanup_old_backups` L334
- def `detect_file_type` L884

## 调用方（谁 import 它）
- character_repository
- code_pattern_learner
- health_check
- learned_knowledge_store
- learning_loop_validator
- legacy_compatibility_registry
- legacy_compatibility_upgrader
- llm_learning_engine
- native_engine_self_builder
- network_learning_health
- …共 17 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
