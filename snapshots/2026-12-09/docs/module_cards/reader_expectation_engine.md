# 模块卡 · core/reader_expectation_engine

> 源: `core/reader_expectation_engine.py` · 1000 行 · 卡生成于 mtime 1796311356
> 职责: reader_expectation_engine.py

## 入口符号（行号定位用，禁止整读源码）
- class `ExpectationType` L79
- class `ExpectationPhase` L87
- class `SubversionTiming` L96
- class `SubversionIntensity` L103
- class `TranscendenceType` L111
- class `ExpectationModel` L125
- class `SubversionPlan` L169
- class `TranscendencePlan` L225
- class `ExpectationCycle` L266
- class `ReaderExpectationEngine` L310
- def `get_reader_expectation_engine` L987
- def `global_expectation_engine` L998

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
- tests/test_reader_feedback_loop.py
- test_50w/test_new_modules.py
