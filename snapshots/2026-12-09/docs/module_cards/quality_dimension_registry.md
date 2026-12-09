# 模块卡 · core/quality_dimension_registry

> 源: `core/quality_dimension_registry.py` · 112 行 · 卡生成于 mtime 1796401364
> 职责: 质量维度级别与否决权单一注册表（Task 7）。

## 入口符号（行号定位用，禁止整读源码）
- class `DimensionLevel` L15
- def `registered_veto_ids` L31
- def `_veto_aliases` L43
- def `normalize_l1_signals` L55
- def `normalize_l0_violations` L72
- def `audit_dimension_config` L89
- def `_audit_one_dimension` L104

## 调用方（谁 import 它）
- chapter_quality_gateway
- quality_inspector

## 它依赖的 core 模块
- quality_scoring_rules

## 读取的配置键
- （无）

## 相关测试
- tests/test_core_fortress_snapshot.py
- tests/test_quality_check_catalog.py
- tests/test_task7_asset_terminal.py
- tests/test_task7_dimension_registry.py
