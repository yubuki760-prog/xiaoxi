# 模块卡 · core/regression_asset_contract_engine

> 源: `core/regression_asset_contract_engine.py` · 718 行 · 卡生成于 mtime 1797157863
> 职责: 🌟 治理专项⑦·回归资产契约引擎（Regression Asset Contract Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `AssetFingerprint` L203
- class `GateCheckContract` L260
- def `_compute_fingerprint` L220
- def `_literal_str` L269
- def `_is_test_asset_name` L276
- def `_extract_asset_paths` L280
- def `_load_tool_module` L302
- def `parse_gate_check_contracts` L318
- def `collect_protected_assets` L388
- def `build_baseline_payload` L409
- def `save_baseline` L426
- def `load_baseline` L438
- def `audit` L453
- def `_au_r1_anchor` L508
- def `_au_r2_reverse` L529
- def `_au_r3_r4_modules` L548
- def `_load_fingerprint_shards` L580
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- regression_asset_r5_rules
- regression_asset_test_truth

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_version_registry.py
- tests/test_regression_asset_targeted_update.py
- tests/test_regression_manifest_sharding.py
