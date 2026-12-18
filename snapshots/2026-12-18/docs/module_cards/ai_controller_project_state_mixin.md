# 模块卡 · core/ai_controller_project_state_mixin

> 源: `core/ai_controller_project_state_mixin.py` · 293 行 · 卡生成于 mtime 1797527528
> 职责: AIController 项目状态管理器同步/自愈 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AIProjectStateSyncMixin` L52
- def `_recovery_progress_value` L11
- def `_integer_value` L24
- def `_book_run_reconciled_total` L33

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- ai_controller_writing_entry_mixin
- authoritative_path_engine
- fallback_trace
- project_state_manager
- psm_accepted_progress
- psm_recovery_identity
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoritative_project_alias.py
- tests/test_book_run_word_finalize_unified.py
- tests/test_psm_accepted_completed_count.py
