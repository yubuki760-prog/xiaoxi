# 模块卡 · core/reader_expectation_engine

> 源: `core/reader_expectation_engine.py` · 1021 行 · 卡生成于 mtime 1797483653
> 职责: reader_expectation_engine.py

## 入口符号（行号定位用，禁止整读源码）
- class `ExpectationType` L86
- class `ExpectationPhase` L94
- class `SubversionTiming` L103
- class `SubversionIntensity` L110
- class `TranscendenceType` L118
- class `ExpectationModel` L132
- class `SubversionPlan` L178
- class `TranscendencePlan` L236
- class `ExpectationCycle` L279
- class `ReaderExpectationEngine` L327
- def `get_reader_expectation_engine` L1008
- def `global_expectation_engine` L1019

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- reader_feedback_loop
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_reader_expectation_input_resilience.py
- tests/test_reader_feedback_loop.py
- test_50w/test_new_modules.py
