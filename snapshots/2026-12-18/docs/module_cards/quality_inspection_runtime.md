# 模块卡 · core/quality_inspection_runtime

> 源: `core/quality_inspection_runtime.py` · 254 行 · 卡生成于 mtime 1797516689
> 职责: QualityInspector 的薄运行时辅助：上下文、字数、文风、分块与报告绑定。

## 入口符号（行号定位用，禁止整读源码）
- def `build_ai_tasks` L18
- def `skip_llm_tasks` L47
- def `run_comprehensive_analysis` L59
- def `_run_comprehensive_chunks` L91
- def `record_comprehensive_skipped` L119
- def `install_review_read_guards` L124
- def `prepare_quality_context` L129
- def `apply_context_metadata` L142
- def `bind_report_source` L160
- def `_word_count_outcome` L173
- def `_word_count_limit` L187
- def `check_word_count` L196
- def `check_ai_style` L218
- def `expand_ai_tasks` L240

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- adjacent_chapter_review
- authoring_meta_quarantine
- chapter_lifecycle
- outline_boundary_review
- quality_comprehensive_coverage
- quality_context_assembler
- quality_result_merger
- quality_unevaluated_checks
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_adjacent_chapter_continuity.py
- tests/test_authoring_meta_quarantine.py
- tests/test_chapter_quality_rewrite_evidence.py
- tests/test_inspection_coverage.py
- tests/test_opening_gate_weight.py
