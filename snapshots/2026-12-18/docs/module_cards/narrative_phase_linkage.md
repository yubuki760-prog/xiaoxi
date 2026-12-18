# 模块卡 · core/narrative_phase_linkage

> 源: `core/narrative_phase_linkage.py` · 262 行 · 卡生成于 mtime 1797532205
> 职责: 项目级情感事件 → 叙事阶段张力联动（GI-20261216-125109-93d02c）。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPhaseRecordStore` L39
- def `archive_path` L34
- def `get_project_phase_store` L184
- def `_extract_event_kwargs` L189
- def `_apply_global_emotion` L198
- def `handle_emotion_recorded` L222

## 调用方（谁 import 它）
- narrative_structure_engine

## 它依赖的 core 模块
- narrative_phase_constants
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_emotional_arc_project_scoping.py
- tests/test_import_cycles.py
- tests/test_narrative_phase_project_linkage.py
