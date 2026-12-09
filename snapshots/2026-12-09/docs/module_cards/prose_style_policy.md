# 模块卡 · core/prose_style_policy

> 源: `core/prose_style_policy.py` · 201 行 · 卡生成于 mtime 1796558825
> 职责: AC-13/15 的轻量默认政策与旧文风来源视图。

## 入口符号（行号定位用，禁止整读源码）
- def `normalize_prose_policy` L35
- def `creation_style_sources` L54
- def `_source_record` L76
- def `_from_metadata` L80
- def `classify_style_value` L89
- def `_read_plan` L107
- def `_style_sources` L115
- def `scan_project_style_sources` L120
- def `_prompt_style_parts` L133
- def `effective_style_for_prompt` L142
- def `_can_clear` L159
- def `_fields_to_clear` L165
- def `clear_non_author_style_overrides` L175

## 调用方（谁 import 它）
- ai_controller_routing_helpers
- chapter_prompt_assembly_mixin
- project_creation_service

## 它依赖的 core 模块
- prose_preference_policy
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_prose_style_provenance.py
