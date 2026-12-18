# 模块卡 · core/opening_chapter_engine

> 源: `core/opening_chapter_engine.py` · 1463 行 · 卡生成于 mtime 1796825470
> 职责: 🌟 V20.0-OPENING-ARCH: 开篇章节引擎（OpeningChapterEngine）

## 入口符号（行号定位用，禁止整读源码）
- class `OpeningChapterEngine` L332
- def `_normalized_total_chapters` L318
- def `_normalized_chapter_num` L325
- def `get_opening_chapter_engine` L1458

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- chapter_prompt_assembly_mixin
- lore_revelation_manager
- opening_scorer
- outline_volume_generator_mixin
- plot_arc_generator
- plot_flow_session
- quality_inspector
- quality_opening_check_mixin
- rewrite_budget_policy

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_full_feature_implementation_matrix.py
- tests/test_genre_soften_p1.py
- tests/test_opening_api_disposition.py
- tests/test_opening_chapter_integration.py
- tests/test_opening_chapter_total_normalization.py
