# 模块卡 · core/chapter_accepted_summary

> 源: `core/chapter_accepted_summary.py` · 158 行 · 卡生成于 mtime 1797184917
> 职责: accepted 正文的独立事实摘要；正文截断永远不能冒充摘要。

## 入口符号（行号定位用，禁止整读源码）
- def `_response_text` L26
- def `existing_accepted_summary` L35
- def `sync_summary_from_artifact` L58
- def `accepted_summary_for_persistence` L80
- def `_request_summary` L105
- def `generate_accepted_summary` L134

## 调用方（谁 import 它）
- arc_six_piece_persistence
- chapter_application_service
- chapter_summary_artifact_recovery

## 它依赖的 core 模块
- chapter_summary_evidence
- llm_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_summary_generation.py
- tests/test_arc_accepted_identity_projection.py
- tests/test_book_run_entry.py
- tests/test_book_run_finalize.py
