# 模块卡 · core/prose_local_revision

> 源: `core/prose_local_revision.py` · 441 行 · 卡生成于 mtime 1796662320
> 职责: N5 局部精修：精确 span、事实保护、独立 diff 报告与候选幂等。

## 入口符号（行号定位用，禁止整读源码）
- class `RevisionConflictError` L25
- def `_value_error` L29
- def `_conflict_error` L33
- def `_violation` L37
- def `_protected_tokens` L41
- def `_missing_tokens` L48
- def `_span_bounds` L62
- def `_normalize_replacement` L76
- def `_validate_replacements` L91
- def `apply_revision_plan` L104
- def `select_safe_spans` L147
- def `_strong_absurd_revision_lines` L179
- def `_author_directive_lines` L189
- def `build_revision_prompt` L194
- def `prepare_revision` L212
- def `_revision_response_content` L228
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- prose_reading_app
- prose_revision_service

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store
- json_utils
- projection_impact
- prose_revision_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_prose_local_revision.py
- tests/test_prose_reading_panel.py
- tests/test_revision_projection_export_e2e.py
