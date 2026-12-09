# 模块卡 · core/path_utils

> 源: `core/path_utils.py` · 564 行 · 卡生成于 mtime 1796488430
> 职责: 路径工具集 V2 —— 文件名安全化、路径拼接、文件读写、批量操作与元数据管理。

## 入口符号（行号定位用，禁止整读源码）
- class `PathRegistry` L125
- class `FileOperations` L218
- class `DirectorySync` L295
- class `EnhancedFileFinder` L406
- class `BatchRenamer` L477
- def `read_text_file` L39
- def `write_text_file` L48
- def `get_project_dir` L65
- def `get_overall_outline_dir` L86
- def `get_chapter_outline_dir` L101

## 调用方（谁 import 它）
- audit_freshness
- book_export_service
- book_final_audit
- chapter_state_store
- outline_manager
- outline_project_paths_mixin

## 它依赖的 core 模块
- authoritative_path_engine
- paths
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
