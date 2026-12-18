# 模块卡 · core/legacy_compatibility_upgrader

> 源: `core/legacy_compatibility_upgrader.py` · 339 行 · 卡生成于 mtime 1797351507
> 职责: 旧版兼容迁移器 V2 —— 候选扫描、分类迁移、增量升级与历史管理。

## 入口符号（行号定位用，禁止整读源码）
- class `LegacyCompatibilityUpgrader` L34

## 调用方（谁 import 它）
- gui_quick_actions

## 它依赖的 core 模块
- legacy_compatibility_registry
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_candidate_input_errors.py
- tests/test_legacy_compatibility_upgrade_safety.py
- tests/test_legacy_health_report_invalid_inputs.py
- tests/test_quality_legacy_envelope_coverage.py
- tests/test_quality_unlocatable_claim_gate.py
