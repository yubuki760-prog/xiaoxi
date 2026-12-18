# 模块卡 · core/self_check_import_repair

> 源: `core/self_check_import_repair.py` · 150 行 · 卡生成于 mtime 1796878668
> 职责: Confirmed, reversible import-path repairs used by the legacy self-check.

## 入口符号（行号定位用，禁止整读源码）
- def `backup_file` L15
- def `atomic_write_text` L32
- def `missing_top_level_core_module` L51
- def `_relative_parent_parts` L64
- def `_module_target_exists` L71
- def `_rewrite_exact_alias` L78
- def `fix_core_imports` L98
- def `discard_import_cache` L129
- def `restore_backup` L140

## 调用方（谁 import 它）
- self_check_and_autofix

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
