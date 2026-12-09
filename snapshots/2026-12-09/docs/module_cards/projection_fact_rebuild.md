# 模块卡 · core/projection_fact_rebuild

> 源: `core/projection_fact_rebuild.py` · 164 行 · 卡生成于 mtime 1796668003
> 职责: 按章 facts 证据快照：只重算本章事实，不重放全局人物/伏笔副作用。

## 入口符号（行号定位用，禁止整读源码）
- def `_snapshot_path` L18
- def `_default_extractor` L22
- def `_verified_facts` L32
- def `_character_fact_lines` L59
- def `_event_fact_lines` L71
- def `load_fact_snapshot` L88
- def `rebuild_chapter_facts_projection` L110

## 调用方（谁 import 它）
- chapter_state_lifecycle_mixin

## 它依赖的 core 模块
- chapter_generation_pipeline_mixin
- chapter_generator
- chapter_state_store
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_projection_fact_rebuild.py
