# 模块卡 · core/paths

> 源: `core/paths.py` · 694 行 · 卡生成于 mtime 1796992491
> 职责: 路径管理子系统 V2 —— 统一根目录检测、项目路径解析、路径安全验证与磁盘监控。

## 入口符号（行号定位用，禁止整读源码）
- class `PathValidator` L159
- class `ProjectPathResolver` L253
- class `FileFinder` L469
- class `PathManager` L547
- def `_detect_base_dir` L39
- def `ensure_path` L95
- def `sanitize_path` L119
- def `safe_join` L131
- def `ensure_dir` L147
- def `is_dir_writable` L403
- def `resolve_self_awareness_dir` L415
- def `write_current_topic` L422
- def `iter_matching_files` L435

## 调用方（谁 import 它）
- adaptive_configuration_system
- ai_controller_component_init_mixin
- ai_controller_helpers
- ai_controller_writing_entry_mixin
- authoritative_path_engine
- chapter_writing_planner
- character_relationship_graph
- character_voice_fingerprint
- chat_application_service
- config
- …共 68 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_architecture_contract.py
- tests/test_arch_dep_graph.py
- tests/test_book_audit_freshness.py
- tests/test_book_final_audit.py
- tests/test_capability_degradation_input_resilience.py
