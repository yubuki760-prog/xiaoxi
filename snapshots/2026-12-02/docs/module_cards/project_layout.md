# 模块卡 · core/project_layout

> 源: `core/project_layout.py` · 495 行 · 卡生成于 mtime 1791969366
> 职责: 工程路径权威模块。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectLayout` L32
- def `chapter_body_candidates` L298
- def `chapter_body_path` L312
- def `chapter_body_exists` L325
- def `novel_projects_root` L346
- def `candidate_project_dirs` L359
- def `last_written_chapter` L390
- def `sanitize_project_component` L434
- def `project_name_base` L441
- def `project_dir_name` L451
- def `ensure_project_dir` L461

## 调用方（谁 import 它）
- ai_controller
- ai_controller_helpers
- chapter_generator
- chapter_generator_patch
- chapter_persistence_subscriber
- context_builder
- project_persistence_manager
- project_template_generator
- quality_inspector
- quality_scoring_rules
- …共 12 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- core/tests/test_chapter_persistence.py
- core/tests/test_full_project_e2e.py
- core/tests/test_multi_project_isolation.py
- core/tests/test_p1_shared_foundation.py
- core/tests/test_p2_back_stage.py
