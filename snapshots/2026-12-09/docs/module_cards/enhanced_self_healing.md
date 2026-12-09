# 模块卡 · core/enhanced_self_healing

> 源: `core/enhanced_self_healing.py` · 1923 行 · 卡生成于 mtime 1792394652
> 职责: 增强型自愈系统（V7.11-5）。

## 入口符号（行号定位用，禁止整读源码）
- class `FailureType` L69
- class `FallbackStrategy` L83
- class `HealingStatus` L94
- class `SeverityLevel` L107
- class `FailureAnalysis` L121
- class `FallbackOperation` L178
- class `FallbackPlan` L219
- class `FallbackResult` L266
- class `FailurePattern` L312
- class `HealingSession` L365
- class `_IntegrationHelper` L519
- class `EnhancedSelfHealing` L673
- def `_utc_now_iso` L421
- def `_generate_id` L426
- def `_compute_signature` L433
- def `_similarity` L440
- def `_safe_json_load` L456
- def `_safe_json_save` L474
- def `_safe_jsonl_append` L485
- def `_safe_jsonl_load` L497
- def `get_enhanced_self_healing` L1872
- def `quick_heal` L1890
- def `analyze_only` L1903
- def `get_healing_stats` L1916
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- system_health_monitor

## 它依赖的 core 模块
- safe_utils
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_p1c_capability_bus_phantom_providers.py
- tests/test_risk_and_executor_integration_wiring.py
