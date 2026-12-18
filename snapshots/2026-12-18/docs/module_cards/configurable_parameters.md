# 模块卡 · core/configurable_parameters

> 源: `core/configurable_parameters.py` · 571 行 · 卡生成于 mtime 1796994148
> 职责: 可配置参数管理器 (V8.0)

## 入口符号（行号定位用，禁止整读源码）
- class `ConfigurableParameters` L302
- def `get_param` L513
- def `get_category_params` L518
- def `set_param` L523
- def `patch_module_params` L532
- def `initialize_default_configs` L557

## 调用方（谁 import 它）
- context_builder
- context_integrity_engine
- quality_inspector
- quality_scoring_rules

## 它依赖的 core 模块
- atomic_write
- paths
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_genre_soften_p4.py
- tests/test_legacy_configurable_genre_path.py
