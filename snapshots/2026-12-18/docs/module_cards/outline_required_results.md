# 模块卡 · core/outline_required_results

> 源: `core/outline_required_results.py` · 283 行 · 卡生成于 mtime 1797405727
> 职责: 本章结果性节拍兑现审查：逐项核对章纲承诺，防止过程替代结果。

## 入口符号（行号定位用，禁止整读源码）
- def `_number` L11
- def `chapter_row` L18
- def `obligations` L28
- def `_normalized` L34
- def `_basis_supported` L38
- def `_unavailable` L46
- def `_prompt` L55
- def `_quotes` L83
- def `_archive_contradiction` L89
- def `_result_record` L101
- def `_basis_matches` L111
- def `_completed_evidence` L117
- def `_missing_bucket` L126
- def `_classify_result` L134
- def `_uncovered_obligations` L160
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- outline_atomic_results
- quality_decision_evidence

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_application_service.py
- tests/test_outline_required_results.py
- tests/test_quality_evaluation_repair_disposition.py
