# 模块卡 · core/granular_revision_engine

> 源: `core/granular_revision_engine.py` · 293 行 · 卡生成于 mtime 1797397020
> 职责: 细粒度修订引擎（Granular Revision Engine, GRE）

## 入口符号（行号定位用，禁止整读源码）
- class `RevisionSuggestion` L69
- class `GranularRevisionEngine` L97
- def `_context_character_names` L245
- def `attach_identity_continuity_candidates` L251
- def `get_granular_revision_engine` L280
- def `reset_granular_revision_engine` L290

## 调用方（谁 import 它）
- arc_chapter_rewrite
- chapter_quality_gateway
- quality_dimension_scoring_mixin
- quality_inspector

## 它依赖的 core 模块
- identity_continuity_check
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_identity_continuity_findings.py
- tests/test_task7_asset_terminal.py
