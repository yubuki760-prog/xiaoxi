# 模块卡 · core/project_layout

> 源: `core/project_layout.py` · 598 行 · 卡生成于 mtime 1797529455
> 职责: 工程路径权威模块。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectLayout` L58
- def `chapter_body_candidates` L368
- def `chapter_body_path` L382
- def `chapter_body_exists` L395
- def `novel_projects_root` L416
- def `_id_project_dirs` L429
- def `candidate_project_dirs` L447
- def `last_written_chapter` L472
- def `sanitize_project_component` L516
- def `project_name_base` L523
- def `project_dir_name` L533
- def `ensure_project_dir` L543
- def `_resolve_project_dir_from_filepath` L580

## 调用方（谁 import 它）
- accepted_artifact_recovery
- ai_controller
- ai_controller_chapter_support
- ai_controller_helpers
- ai_controller_outline_actions_mixin
- ai_controller_runtime_mixin
- arc_six_piece_persistence
- audit_freshness
- book_export_service
- book_run_acceptance_evidence
- …共 42 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_projection_exception_recovery.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
