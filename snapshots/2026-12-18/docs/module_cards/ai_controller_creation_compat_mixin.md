# 模块卡 · core/ai_controller_creation_compat_mixin

> 源: `core/ai_controller_creation_compat_mixin.py` · 293 行 · 卡生成于 mtime 1796633658
> 职责: AIController 立项应用服务兼容委托 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AICreationCompatMixin` L17
- def `_creation_service_for` L7
- def `_handle_project_creation_spec_payload` L204
- def `_handle_project_creation_status_reset` L209
- def `_extract_setting_veto` L214
- def `_merge_user_decisions_into_spec` L219
- def `_handle_project_creation_confirm_resolve` L224
- def `_handle_project_creation_confirm_commit` L229
- def `_handle_project_creation_extract_flow` L234
- def `_handle_project_creation_finish` L239
- def `_spec_recover_find_active_task` L244
- def `_spec_recover_activate_task` L249
- def `_spec_recover_disk_fallback` L254
- def `_spec_recover_reapply_pending` L259
- def `_apc_enhance_quality_pass` L264
- def `_project_creation_impl` L269
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_spec_extraction_mixin

## 它依赖的 core 模块
- project_creation_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_ghost_phase_and_quality_delegate.py
