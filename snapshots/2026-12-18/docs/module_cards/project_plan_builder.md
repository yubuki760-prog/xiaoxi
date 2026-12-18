# 模块卡 · core/project_plan_builder

> 源: `core/project_plan_builder.py` · 704 行 · 卡生成于 mtime 1797178086
> 职责: Project Plan Builder – 将已经完整的项目规格（dict）转化为 **详细工程计划**（JSON + Markdown）。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPlanBuilder` L32

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- anachronism_filter
- config
- dynamic_genre_adapter
- llm_utils
- log_compat
- opening_reader_contract
- plan_pollution_negative_context
- prompt_manager
- safe_exceptions
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_author_prose_directives.py
- tests/test_f6_artifact_names.py
- tests/test_project_creation_prompt_provenance.py
- tests/test_project_integrity_contract.py
