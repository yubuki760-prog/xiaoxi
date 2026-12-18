# 模块卡 · core/chapter_accepted_fact_effects

> 源: `core/chapter_accepted_fact_effects.py` · 84 行 · 卡生成于 mtime 1797176182
> 职责: accepted 后的事实快照与全局记忆同步；失败显式留回执，不阻断 accepted。

## 入口符号（行号定位用，禁止整读源码）
- def `_extract_arc_facts` L7
- def `project_generation_facts` L18
- def `record_fact_projection_receipt` L57
- def `project_and_record` L65

## 调用方（谁 import 它）
- chapter_accepted_effects

## 它依赖的 core 模块
- fallback_trace
- llm_utils
- memory_projection_rebuild
- projection_fact_rebuild

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
