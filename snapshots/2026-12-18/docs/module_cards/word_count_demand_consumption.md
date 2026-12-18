# 模块卡 · core/word_count_demand_consumption

> 源: `core/word_count_demand_consumption.py` · 212 行 · 卡生成于 mtime 1797421452
> 职责: 中途字数需求的显式字段识别、内存更新与 manifest 原子提交。

## 入口符号（行号定位用，禁止整读源码）
- def `_demand_word_count` L9
- def `_demand_field_sources` L22
- def `_explicit_word_count_fields` L30
- def `_is_per_chapter_word_count_demand` L47
- def `_demand_per_chapter_target` L58
- def `_word_count_targets` L74
- def `_word_count_target_consume` L85
- def `_word_count_consume_error` L114
- def `_apply_memory_word_count` L123
- def `_apply_manifest_word_count` L142
- def `_ensure_plan_manifest_initialized` L185
- def `_word_count_effect_key` L203

## 调用方（谁 import 它）
- ai_controller_demand_helpers

## 它依赖的 core 模块
- ai_controller_creation_helpers
- plan_manifest
- plan_numeric_policy
- plan_revision_service
- safe_utils
- spec_schema

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
