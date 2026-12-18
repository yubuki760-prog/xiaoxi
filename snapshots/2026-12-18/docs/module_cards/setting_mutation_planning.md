# 模块卡 · core/setting_mutation_planning

> 源: `core/setting_mutation_planning.py` · 237 行 · 卡生成于 mtime 1797517245
> 职责: 设定变更的目标定位、改名解析与卡片准备纯逻辑。

## 入口符号（行号定位用，禁止整读源码）
- def `_card_matches` L25
- def `_id_candidates` L31
- def `_name_candidates` L38
- def `_target_candidates` L47
- def `_ambiguous` L57
- def `_find_target` L68
- def `_valid_rename_match` L73
- def `_rename_value` L81
- def `_apply_rename` L92
- def `_add_card` L107
- def `_new_card` L125
- def `_prepare_delete_branch` L135
- def `_first_or_empty` L157
- def `_prepare_mutation` L164
- def `_find_name_duplicate` L189
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- setting_mutation_service

## 它依赖的 core 模块
- setting_mutation_planning_fields

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
