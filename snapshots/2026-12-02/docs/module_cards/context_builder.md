# 模块卡 · core/context_builder

> 源: `core/context_builder.py` · 3407 行 · 卡生成于 mtime 1792321117
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBuilder` L96
- def `_get_ga_cb` L20
- def `_atomic_write_json` L79
- def `_robust_read_json` L84

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- atomic_write
- character_relationship_graph
- character_repository
- character_voice_fingerprint
- config
- configurable_parameters
- context_integrity_engine
- foreshadowing_payoff_manager
- genre_awareness
- knowledge_gap_researcher

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `OUTLINE_DIR_NAME`

## 相关测试
- tests/test_cross_step_compatibility_matrix.py
- tests/test_extreme_boundary_stress.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_memory_chain_repair.py
