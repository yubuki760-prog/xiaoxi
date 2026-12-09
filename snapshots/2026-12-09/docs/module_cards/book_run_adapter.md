# 模块卡 · core/book_run_adapter

> 源: `core/book_run_adapter.py` · 1203 行 · 卡生成于 mtime 1796722233
> 职责: BookRun 与真实写作链之间的应用适配器。

## 入口符号（行号定位用，禁止整读源码）
- class `ActiveChainBookAdapter` L48

## 调用方（谁 import 它）
- ai_controller_helpers
- ai_controller_writing_entry_mixin

## 它依赖的 core 模块
- book_final_audit
- book_run_export
- chapter_application_service
- chapter_generation_commit
- chapter_lifecycle
- chapter_persistence_subscriber
- chapter_quality_gateway
- chapter_state_store
- config
- fallback_trace

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac12_export_matrix.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_book_run.py
- tests/test_book_run_adapter.py
