# 模块卡 · core/project_path_manager

> 源: `core/project_path_manager.py` · 128 行 · 卡生成于 mtime 1796991109
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPathManager` L20
- def `sanitize_path_component` L10

## 调用方（谁 import 它）
- ai_controller_patch
- chapter_generator_patch
- chapter_persistence_mixin
- outline_generation_flow_support

## 它依赖的 core 模块
- （无）

## 读取的配置键
- `NOVEL_PROJECTS_DIR`
- `PROJECT_PREFIX_ENABLED`
- `PROJECT_PREFIX_FORMAT`

## 相关测试
- tests/test_legacy_project_path_safety.py
