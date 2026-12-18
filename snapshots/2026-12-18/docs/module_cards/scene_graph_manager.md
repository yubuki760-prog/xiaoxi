# 模块卡 · core/scene_graph_manager

> 源: `core/scene_graph_manager.py` · 705 行 · 卡生成于 mtime 1797132956
> 职责: SceneGraphManager – 场景图 + 因果支路管理器（完整增强版 V2）

## 入口符号（行号定位用，禁止整读源码）
- class `SceneGraphManager` L91
- def `_scene_int` L31
- def `scene_task_id_for` L38
- def `_scene_matches` L52
- def `_merge_scene_characters` L66
- def `_merge_scene_events` L75

## 调用方（谁 import 它）
- ai_controller
- chapter_state_lifecycle_mixin
- context_character_lines_mixin

## 它依赖的 core 模块
- chapter_generator_scene_helpers
- config
- json_utils
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_scene_graph_wiring.py
