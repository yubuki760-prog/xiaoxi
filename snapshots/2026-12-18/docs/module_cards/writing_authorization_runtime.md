# 模块卡 · core/writing_authorization_runtime

> 源: `core/writing_authorization_runtime.py` · 123 行 · 卡生成于 mtime 1796971195
> 职责: 在写作许可检查前恢复显式授权；不替代 PSM 身份/就绪检查。

## 入口符号（行号定位用，禁止整读源码）
- def `_authorization_host_ready` L10
- def `_confirmed_outline` L15
- def `_persist_grant_if_present` L19
- def `prepare_generation_authorization` L25
- def `_validate_request` L50
- def `_outline_validation_error` L66
- def `persist_writing_authorization` L80
- def `_persist_authorized_state` L93
- def `sync_failure` L118

## 调用方（谁 import 它）
- ai_controller_chapter_actions_support
- book_run_adapter
- chapter_authorization_gate

## 它依赖的 core 模块
- authoring_meta_quarantine
- outline_confirmation_guard
- writing_authorization

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_runtime_guards.py
- tests/test_chapter_range_explicit_input.py
- tests/test_legacy_chapter_rewrite_backup.py
- tests/test_writing_authorization.py
