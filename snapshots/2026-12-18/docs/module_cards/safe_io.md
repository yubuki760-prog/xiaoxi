# 模块卡 · core/safe_io

> 源: `core/safe_io.py` · 1036 行 · 卡生成于 mtime 1797501296
> 职责: 安全 I/O 子系统 V2 —— 全面防护路径遍历、数据损坏与并发冲突。

## 入口符号（行号定位用，禁止整读源码）
- class `SafePath` L402
- class `SafeFileWriter` L575
- class `SafeDirectory` L692
- class `FileLock` L824
- def `sanitize_path_component` L69
- def `_ensure_parent_dir` L117
- def `extended_path` L125
- def `_atomic_rename` L142
- def `_calculate_checksum` L160
- def `safe_dump_json` L175
- def `safe_load_json` L304
- def `_cleanup_old_backups` L380
- def `detect_file_type` L945

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- atomic_write
- book_run
- book_run_export_support
- chapter_accepted_quality_recovery
- chapter_interrupted_state_recovery
- chapter_projection_current_recovery
- chapter_projection_receipt
- chapter_quality_receipt
- chapter_state_store
- …共 37 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_deep_path_atomic_write_resilience.py
- tests/test_r3_callable_fallback_fixes.py
- tests/test_safe_io_input_resilience.py
