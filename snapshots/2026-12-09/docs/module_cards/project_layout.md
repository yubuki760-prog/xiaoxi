# 模块卡 · core/project_layout

> 源: `core/project_layout.py` · 561 行 · 卡生成于 mtime 1796193631
> 职责: 工程路径权威模块。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectLayout` L54
- def `chapter_body_candidates` L364
- def `chapter_body_path` L378
- def `chapter_body_exists` L391
- def `novel_projects_root` L412
- def `candidate_project_dirs` L425
- def `last_written_chapter` L456
- def `sanitize_project_component` L500
- def `project_name_base` L507
- def `project_dir_name` L517
- def `ensure_project_dir` L527

## 调用方（谁 import 它）
- ai_controller
- ai_controller_chapter_support
- ai_controller_helpers
- ai_controller_outline_actions_mixin
- ai_controller_runtime_mixin
- audit_freshness
- book_export_service
- book_run_adapter
- book_run_export
- chapter_generation_commit
- …共 33 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
- tests/test_book_run_adapter.py
