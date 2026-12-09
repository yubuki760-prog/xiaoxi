# 模块卡 · core/safe_io

> 源: `core/safe_io.py` · 990 行 · 卡生成于 mtime 1796581196
> 职责: 安全 I/O 子系统 V2 —— 全面防护路径遍历、数据损坏与并发冲突。

## 入口符号（行号定位用，禁止整读源码）
- class `SafePath` L365
- class `SafeFileWriter` L538
- class `SafeDirectory` L655
- class `FileLock` L778
- def `sanitize_path_component` L68
- def `_ensure_parent_dir` L107
- def `_atomic_rename` L115
- def `_calculate_checksum` L132
- def `safe_dump_json` L147
- def `safe_load_json` L276
- def `_cleanup_old_backups` L343
- def `detect_file_type` L899

## 调用方（谁 import 它）
- atomic_write
- book_run
- book_run_export
- chapter_state_store
- character_repository
- code_pattern_learner
- demand_action_store
- health_check
- learned_knowledge_store
- learning_loop_validator
- …共 26 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_r3_callable_fallback_fixes.py
