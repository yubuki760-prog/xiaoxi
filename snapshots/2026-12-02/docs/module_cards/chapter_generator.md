# 模块卡 · core/chapter_generator

> 源: `core/chapter_generator.py` · 3838 行 · 卡生成于 mtime 1796044049
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterGenerator` L219
- def `_arc_directive` L49
- def `_apply_outline_direction` L75
- def `_phase_judgment_payload` L96
- def `_arc_phase_note` L118
- def `_item_chapter` L150
- def `_memory_fact_text` L165
- def `_memory_fact_texts` L191
- def `create_chapter_generator` L3826

## 调用方（谁 import 它）
- ai_controller
- tests.test_p2_back_stage
- tests.test_round5_regressions

## 它依赖的 core 模块
- config
- creative_autonomy_charter
- deep_lore_expander
- event_tracker
- fallback_trace
- genre_awareness
- highlight_director
- json_utils
- llm_utils
- log_compat

## 读取的配置键
- `CHARACTER_FILE`
- `PROFESSIONAL_LOG_ENABLED`
- `STATE_DIR`
- `TASK_TRACKING_DIR`
- `WORLD_FILE`

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_ai_controller_arc_routing.py
- tests/test_c2_quality_no_fallback.py
- tests/test_card_processor_wiring.py
- tests/test_dynamic_core_protection_category_rules.py
