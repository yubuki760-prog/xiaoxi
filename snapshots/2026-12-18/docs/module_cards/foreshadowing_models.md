# 模块卡 · core/foreshadowing_models

> 源: `core/foreshadowing_models.py` · 333 行 · 卡生成于 mtime 1797440845
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ForeshadowType` L57
- class `PayoffStatus` L124
- class `UrgencyLevel` L152
- class `ForeshadowingSeed` L169
- class `PayoffEvent` L236
- class `PayoffLink` L295

## 调用方（谁 import 它）
- foreshadow_accepted_sync
- foreshadowing_analysis_mixin
- foreshadowing_chain_mixin
- foreshadowing_content_planter
- foreshadowing_payoff_crud_mixin
- foreshadowing_payoff_manager
- foreshadowing_satisfaction_mixin
- foreshadowing_seed_crud_mixin
- foreshadowing_suggestion_mixin
- foreshadowing_utils

## 它依赖的 core 模块
- foreshadowing_chain_model
- foreshadowing_model_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_foreshadowing_analysis_input_resilience.py
- tests/test_foreshadowing_suggestion_input_resilience.py
- tests/test_foreshadow_accepted_source_hash.py
- tests/test_foreshadow_chain_integrity.py
- tests/test_foreshadow_direct_payoff_links.py
