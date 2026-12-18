# 模块卡 · core/project_persistence_manager

> 源: `core/project_persistence_manager.py` · 875 行 · 卡生成于 mtime 1797440444
> 职责: 项目持久化管理器 v1.0

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPersistenceManager` L42
- def `get_persistence_manager` L860

## 调用方（谁 import 它）
- chapter_dirty_recovery
- chapter_persistence_service
- chapter_persistence_subscriber
- tests.test_p1_shared_foundation

## 它依赖的 core 模块
- atomic_write
- fallback_trace
- project_layout
- project_persistence_dirty_state
- project_persistence_input_support
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_projection_compensation.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
- tests/test_c1_atomic_write_sites_b2bii.py
- tests/test_extreme_boundary_stress.py
