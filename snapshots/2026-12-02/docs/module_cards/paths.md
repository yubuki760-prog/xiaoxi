# 模块卡 · core/paths

> 源: `core/paths.py` · 686 行 · 卡生成于 mtime 1796042266
> 职责: 路径管理子系统 V2 —— 统一根目录检测、项目路径解析、路径安全验证与磁盘监控。

## 入口符号（行号定位用，禁止整读源码）
- class `PathValidator` L157
- class `ProjectPathResolver` L245
- class `FileFinder` L461
- class `PathManager` L539
- def `_detect_base_dir` L37
- def `ensure_path` L93
- def `sanitize_path` L117
- def `safe_join` L129
- def `ensure_dir` L145
- def `is_dir_writable` L395
- def `resolve_self_awareness_dir` L407
- def `write_current_topic` L414
- def `iter_matching_files` L427

## 调用方（谁 import 它）
- adaptive_configuration_system
- ai_controller
- ai_controller_helpers
- authoritative_path_engine
- chapter_writing_planner
- character_relationship_graph
- character_voice_fingerprint
- config
- configurable_parameters
- conflict_arc_tracker
- …共 56 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_full_feature_implementation_matrix.py
- tests/test_online_learning_router.py
