# 模块卡 · core/project_persistence_manager

> 源: `core/project_persistence_manager.py` · 844 行 · 卡生成于 mtime 1792332127
> 职责: 项目持久化管理器 v1.0

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPersistenceManager` L41
- def `get_persistence_manager` L829

## 调用方（谁 import 它）
- chapter_persistence_subscriber
- tests.test_p1_shared_foundation

## 它依赖的 core 模块
- atomic_write
- fallback_trace
- project_layout
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_extreme_boundary_stress.py
- core/tests/test_defect_regressions.py
- core/tests/test_full_project_e2e.py
- core/tests/test_multi_project_isolation.py
