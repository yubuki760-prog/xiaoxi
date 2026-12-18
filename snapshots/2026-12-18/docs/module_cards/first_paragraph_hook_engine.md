# 模块卡 · core/first_paragraph_hook_engine

> 源: `core/first_paragraph_hook_engine.py` · 931 行 · 卡生成于 mtime 1797493831
> 职责: 首段钩子引擎（First Paragraph Hook Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `FirstParagraphHookDetector` L29
- class `FirstParagraphHookRewriter` L498
- class `FirstParagraphHookFixer` L672
- def `_detect_env_character_patterns` L249
- def `_detect_lore_philosophy_patterns` L284
- def `_detect_anomaly_hook` L316
- def `_detect_conflict_hook` L343
- def `_detect_mystery_hook` L370
- def `_detect_discovery_hook` L397
- def `_detect_turning_point_hook` L421
- def `_detect_danger_hook` L445
- def `_detect_hook_type` L472
- def `get_first_paragraph_hook_fixer` L926

## 调用方（谁 import 它）
- book_final_audit

## 它依赖的 core 模块
- config

## 读取的配置键
- （无）

## 相关测试
- tests/test_first_paragraph_hook_input_resilience.py
- tests/test_genre_soften_p1.py
- tests/test_opening_reader_prompt_contract.py
- tests/test_plot_arc_flexibility.py
