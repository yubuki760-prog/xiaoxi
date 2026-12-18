# 模块卡 · core/deep_lore_expander

> 源: `core/deep_lore_expander.py` · 443 行 · 卡生成于 mtime 1796912695
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `DeepLoreExpander` L73
- def `_atomic_write_text` L31
- def `_atomic_write_json` L51
- def `_dict_list` L56
- def `_active_named_hook` L63

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- project_creation_service

## 它依赖的 core 模块
- atomic_write
- config
- json_utils
- log_compat
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_genre_soften_p4.py
- tests/test_legacy_deep_lore_dynamic.py
