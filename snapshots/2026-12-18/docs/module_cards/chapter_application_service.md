# 模块卡 · core/chapter_application_service

> 源: `core/chapter_application_service.py` · 933 行 · 卡生成于 mtime 1797530543
> 职责: 章节应用服务：单章、批次与重写共享的唯一编排链。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterResult` L36
- class `ChapterApplicationService` L60
- def `compensate_accepted_skip` L22

## 调用方（谁 import 它）
- ai_controller_helpers
- arc_rejected_commit_support
- book_run_adapter
- task_executor

## 它依赖的 core 模块
- accepted_compensation
- chapter_accepted_effects
- chapter_accepted_summary
- chapter_authorization_gate
- chapter_commit_preparation
- chapter_effect_contract
- chapter_generation_commit
- chapter_persistence_subscriber
- chapter_quality_gateway
- chapter_quality_gateway_rewrite

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac6_quality_entry_parity.py
- tests/test_accepted_artifact_receipt_recovery.py
