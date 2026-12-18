# 模块卡 · core/milestone_tracker

> 源: `core/milestone_tracker.py` · 346 行 · 卡生成于 mtime 1797432401
> 职责: 里程碑追踪器 (Milestone Tracker)

## 入口符号（行号定位用，禁止整读源码）
- class `MilestoneTracker` L49
- def `record_accepted_chapter_milestones` L20

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- chapter_persistence_service
- context_builder

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store
- json_utils
- log_compat
- milestone_outline_loader
- milestone_source_visibility
- project_layout

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_persistence_live_path.py
- tests/test_legacy_milestone_tracker.py
- tests/test_on_demand_layout_contract.py
