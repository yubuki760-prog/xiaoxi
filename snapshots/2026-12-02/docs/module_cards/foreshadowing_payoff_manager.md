# 模块卡 · core/foreshadowing_payoff_manager

> 源: `core/foreshadowing_payoff_manager.py` · 3174 行 · 卡生成于 mtime 1791969364
> 职责: 伏笔呼应管理器（V7.15-1）

## 入口符号（行号定位用，禁止整读源码）
- class `ForeshadowType` L83
- class `PayoffStatus` L150
- class `UrgencyLevel` L178
- class `ForeshadowingSeed` L200
- class `PayoffEvent` L266
- class `PayoffLink` L324
- class `ForeshadowingChain` L365
- class `ForeshadowingPayoffManager` L494
- def `_now_iso` L430
- def `_new_id` L435
- def `_calculate_urgency` L440
- def `_project_state_file` L3022
- def `get_foreshadowing_manager` L3031
- def `collect_contract_seeds` L3060
- def `quick_plant` L3120
- def `quick_payoff` L3147
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_writing_planner
- context_builder
- plot_arc_generator
- plot_flow_session
- quality_inspector

## 它依赖的 core 模块
- enhanced_event_bus
- paths
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
