# 模块卡 · core/project_plan_builder

> 源: `core/project_plan_builder.py` · 626 行 · 卡生成于 mtime 1796671256
> 职责: Project Plan Builder – 将已经完整的项目规格（dict）转化为 **详细工程计划**（JSON + Markdown）。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPlanBuilder` L31

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- anachronism_filter
- config
- dynamic_genre_adapter
- llm_utils
- log_compat
- prompt_manager
- safe_exceptions
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_author_prose_directives.py
- tests/test_f6_artifact_names.py
- tests/test_project_integrity_contract.py
- tests/test_prompt_template_render_contract.py
