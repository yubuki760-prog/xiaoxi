# 模块卡 · core/regression_asset_contract_engine

> 源: `core/regression_asset_contract_engine.py` · 905 行 · 卡生成于 mtime 1796803782
> 职责: 🌟 治理专项⑦·回归资产契约引擎（Regression Asset Contract Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `AssetFingerprint` L185
- class `GateCheckContract` L242
- class `TestModuleReport` L366
- class `_TestEntryVisitor` L421
- def `_compute_fingerprint` L202
- def `_literal_str` L251
- def `_is_test_asset_name` L258
- def `_extract_asset_paths` L262
- def `_load_tool_module` L284
- def `parse_gate_check_contracts` L300
- def `_is_docstring_only_body` L380
- def `_decorator_names` L398
- def `_has_skip_decorator` L412
- def `audit_test_module` L498
- def `collect_protected_assets` L531
- def `build_baseline_payload` L552
- def `save_baseline` L569
- def `load_baseline` L581
- def `audit` L596
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_version_registry.py
- tests/test_regression_asset_targeted_update.py
- tests/test_regression_manifest_sharding.py
