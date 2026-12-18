# 模块卡 · core/null_objects

> 源: `core/null_objects.py` · 637 行 · 卡生成于 mtime 1796991664
> 职责: Null Object Pattern 基础设施（完整增强版 V3）

## 入口符号（行号定位用，禁止整读源码）
- class `DummyBase` L28
- class `DummyTaskPlanner` L184
- class `DummyProgressTracker` L194
- class `DummyLoreRevelationManager` L213
- class `DummyDeepLoreExpander` L220
- class `DummyMemoryGraph` L224
- class `DummyGraphExtractor` L231
- class `DummyEventTracker` L235
- class `DummyChapterCardManager` L242
- class `DummyLoreRetriever` L249
- class `DummyLoreGapAnalyzer` L256
- class `DummyThoughtEngine` L266
- class `DummySceneGraphManager` L293
- class `DummyNativeEngineRouter` L310
- class `DummyDialogAnalyzer` L329
- def `get_null_object` L587
- def `get_all_dummy_stats` L593
- def `get_null_factory` L606
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_event_governance_mixin
- ai_controller_startup_lifecycle
- module_integrity_governance_engine

## 它依赖的 core 模块
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_cohesion_targeted_files.py
- tests/test_legacy_null_factory_snapshot.py
- tests/test_legacy_self_check_safety.py
- tests/test_startup_assembly_contract.py
- test_50w/test_45_governance_engines.py
