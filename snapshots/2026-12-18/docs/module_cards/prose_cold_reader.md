# 模块卡 · core/prose_cold_reader

> 源: `core/prose_cold_reader.py` · 432 行 · 卡生成于 mtime 1797360457
> 职责: N4 自然叙事冷读器（仅显式调用，不自动运行）。

## 入口符号（行号定位用，禁止整读源码）
- class `ColdReadRequest` L34
- class `ColdReadBudget` L51
- def `_base_result` L62
- def `_redact_context` L81
- def `_fit_context` L88
- def `_strong_absurd_review_lines` L111
- def `_collect_signal_hints` L122
- def `_build_prompt` L134
- def `_parse_response_data` L159
- def `_extract_usage` L172
- def `_response_content` L183
- def `_unwrap_response` L190
- def `_coerce_span` L202
- def `_clean_text` L211
- def `_normalize_one_finding` L215
- def `_normalize_findings` L240
- def `_default_model_call` L259
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- gui_prose_reading_panel
- prose_reading_app

## 它依赖的 core 模块
- config
- json_utils
- prose_preference_policy
- prose_signal_hints
- prose_text_signals

## 读取的配置键
- （无）

## 相关测试
- tests/test_prose_cold_reader_nonfinite_span.py
- tests/test_prose_cold_read_advanced_signals.py
- tests/test_prose_cold_read_status.py
- tests/test_prose_preference_policy.py
- tests/test_prose_reading_panel.py
