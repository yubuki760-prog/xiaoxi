# 模块卡 · core/first_paragraph_hook_engine

> 源: `core/first_paragraph_hook_engine.py` · 907 行 · 卡生成于 mtime 1796389776
> 职责: 首段钩子引擎（First Paragraph Hook Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `FirstParagraphHookDetector` L29
- class `FirstParagraphHookRewriter` L490
- class `FirstParagraphHookFixer` L655
- def `_detect_env_character_patterns` L241
- def `_detect_lore_philosophy_patterns` L276
- def `_detect_anomaly_hook` L308
- def `_detect_conflict_hook` L335
- def `_detect_mystery_hook` L362
- def `_detect_discovery_hook` L389
- def `_detect_turning_point_hook` L413
- def `_detect_danger_hook` L437
- def `_detect_hook_type` L464
- def `get_first_paragraph_hook_fixer` L902

## 调用方（谁 import 它）
- book_final_audit
- plot_arc_generator
- plot_flow_session

## 它依赖的 core 模块
- config

## 读取的配置键
- （无）

## 相关测试
- tests/test_genre_soften_p1.py
- tests/test_plot_arc_flexibility.py
