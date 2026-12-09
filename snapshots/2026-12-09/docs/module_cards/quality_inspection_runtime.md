# 模块卡 · core/quality_inspection_runtime

> 源: `core/quality_inspection_runtime.py` · 181 行 · 卡生成于 mtime 1796670001
> 职责: QualityInspector 的薄运行时辅助：上下文、字数、文风、分块与报告绑定。

## 入口符号（行号定位用，禁止整读源码）
- def `prepare_quality_context` L15
- def `apply_context_metadata` L27
- def `bind_report_source` L45
- def `_word_count_outcome` L58
- def `check_word_count` L72
- def `check_ai_style` L93
- def `expand_ai_tasks` L115
- def `finish_chunk_results` L132
- def `_apply_result_coverage` L138
- def `_merge_incomplete_ai_result` L143
- def `_merge_complete_ai_result` L160
- def `merge_ai_result` L175

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- chapter_lifecycle
- quality_context_assembler
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
