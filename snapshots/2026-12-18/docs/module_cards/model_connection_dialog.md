# 模块卡 · core/model_connection_dialog

> 源: `core/model_connection_dialog.py` · 584 行 · 卡生成于 mtime 1796042971
> 职责: 模型连接弹窗（API / 本地模型）—— exe 启动配置入口。

## 入口符号（行号定位用，禁止整读源码）
- class `ConnectionConfigError` L46
- def `verify_env` L55
- def `_normalize_mode` L63
- def `build_env_updates` L73
- def `save_connection` L118
- def `current_connection` L129
- def `is_gguf_file` L158
- def `looks_like_model_file` L170
- def `scan_local_models` L178
- def `_dir_entry_kind` L207
- def `_find_model_dirs` L220
- def `_drive_roots` L243
- def `default_model_roots` L247
- def `auto_search_models` L282
- def `probe_api_connection` L309
- def `apply_env_hot_reload` L347
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- gui

## 它依赖的 core 模块
- xiaoxi_engine.registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_model_connection_dialog.py
