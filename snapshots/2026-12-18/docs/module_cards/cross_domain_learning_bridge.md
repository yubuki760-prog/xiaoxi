# 模块卡 · core/cross_domain_learning_bridge

> 源: `core/cross_domain_learning_bridge.py` · 2265 行 · 卡生成于 mtime 1797318784
> 职责: Cross-Domain Learning Bridge - V7.12-5

## 入口符号（行号定位用，禁止整读源码）
- class `TransferablePattern` L61
- class `PatternMapping` L121
- class `LearningTransfer` L174
- class `DomainKnowledgeBase` L228
- class `CrossDomainLearningBridge` L516
- def `get_cross_domain_bridge` L2195
- def `reset_cross_domain_bridge` L2216
- def `quick_extract_patterns` L2228
- def `quick_find_analogies` L2233
- def `quick_transfer_pattern` L2240
- def `quick_get_insights` L2247
- def `quick_get_recommendations` L2252
- def `quick_get_domain_summary` L2257
- def `quick_build_graph` L2262

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- experience_distiller

## 它依赖的 core 模块
- paths
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_cross_domain_transfer_idempotency.py
