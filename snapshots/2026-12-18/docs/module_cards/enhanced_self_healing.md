# 模块卡 · core/enhanced_self_healing

> 源: `core/enhanced_self_healing.py` · 1909 行 · 卡生成于 mtime 1797316767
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
- class `FailurePattern` L316
- class `HealingSession` L369
- class `_IntegrationHelper` L523
- class `EnhancedSelfHealing` L677
- def `_utc_now_iso` L425
- def `_generate_id` L430
- def `_compute_signature` L437
- def `_similarity` L444
- def `_safe_json_load` L460
- def `_safe_json_save` L478
- def `_safe_jsonl_append` L489
- def `_safe_jsonl_load` L501
- def `get_enhanced_self_healing` L1858
- def `quick_heal` L1876
- def `analyze_only` L1889
- def `get_healing_stats` L1902
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- system_health_monitor

## 它依赖的 core 模块
- healing_outcome_policy
- safe_utils
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_p1c_capability_bus_phantom_providers.py
- tests/test_risk_and_executor_integration_wiring.py
- tests/test_self_healing_honesty.py
