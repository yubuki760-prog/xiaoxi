# 模块卡 · core/chapter_application_service

> 源: `core/chapter_application_service.py` · 930 行 · 卡生成于 mtime 1796720524
> 职责: 章节应用服务：单章、批次与重写共享的唯一编排链。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterResult` L29
- class `ChapterApplicationService` L53
- def `_is_legacy_override` L20

## 调用方（谁 import 它）
- ai_controller_helpers
- book_run_adapter
- task_executor

## 它依赖的 core 模块
- ai_controller_helpers
- chapter_effect_contract
- chapter_generation_commit
- chapter_persistence_subscriber
- chapter_quality_gateway
- chapter_state_store
- enhanced_event_bus
- fallback_trace
- quality_envelope
- refusal_recovery

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac6_quality_entry_parity.py
- tests/test_architecture_contract.py
