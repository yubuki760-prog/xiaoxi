# 模块卡 · core/setting_mutation_planning_fields

> 源: `core/setting_mutation_planning_fields.py` · 181 行 · 卡生成于 mtime 1797517245
> 职责: 设定变更的字段级修改/删除解析与 detail 条目应用。

## 入口符号（行号定位用，禁止整读源码）
- def `_field_target_ok` L19
- def `_field_value_from_match` L31
- def `_field_key_for_word` L40
- def `_field_modify_value` L44
- def `_apply_field_patch` L59
- def `_strip_field_tail` L85
- def `_field_delete_word` L90
- def `_field_delete_value` L98
- def `_field_entry_present` L115
- def `_detail_items` L133
- def `_apply_field_removal` L146
- def `_delete_tail_unrecognized` L172

## 调用方（谁 import 它）
- ai_controller_demand_support
- setting_mutation_planning
- setting_mutation_service
- user_demand_analysis_mixin

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
