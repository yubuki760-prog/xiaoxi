# 模块卡 · core/prompt_architecture_engine

> 源: `core/prompt_architecture_engine.py` · 2105 行 · 卡生成于 mtime 1796533321
> 职责: Prompt架构重构引擎 - 版本 1.35.00

## 入口符号（行号定位用，禁止整读源码）
- class `TokenEstimator` L63
- class `BlockCategory` L177
- class `PositionPreference` L196
- class `PromptBlock` L205
- class `PromptBlockBuilder` L311
- class `PromptArchitecture` L417
- def `create_block_from_template` L1800
- def `create_prompt_architecture` L1844
- def `create_chapter_prompt_architecture` L1867
- def `_st_run` L1914
- def `_st_test_token_estimator` L1924
- def `_st_test_prompt_block` L1931
- def `_st_test_builder` L1944
- def `_st_test_assemble` L1958
- def `_st_require_arch` L1974
- def `_st_test_distribution` L1980
- def `_st_test_validate` L1989
- def `_st_test_optimize` L1998
- def `_st_test_compress` L2009
- def `_st_test_clone` L2022
- def `_st_test_export_import` L2030
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- v35_ultimate_enhancer

## 它依赖的 core 模块
- log_compat
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_author_prose_directives.py
- tests/test_demand_fidelity_gen_prompt.py
