# 模块卡 · core/disk_cache_manager

> 源: `core/disk_cache_manager.py` · 270 行 · 卡生成于 mtime 1796909643
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `_RestrictedUnpickler` L26
- class `DiskCacheManager` L48
- def `_safe_pickle_loads` L41
- def `save_conversation_to_disk` L253
- def `load_conversation_from_disk` L256
- def `save_chapter_to_disk` L259
- def `load_chapter_from_disk` L262
- def `get_disk_cache_manager` L266

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_helpers

## 它依赖的 core 模块
- config
- log_compat
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_disk_cache_locks.py
