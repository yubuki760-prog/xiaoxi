# 模块卡 · core/authoring_meta_quarantine

> 源: `core/authoring_meta_quarantine.py` · 116 行 · 卡生成于 mtime 1796987365
> 职责: 元指令净化兼容门面；实现位于无内部依赖的 authoring_meta_filter。

## 入口符号（行号定位用，禁止整读源码）
- def `install_review_read_guards` L74
- def `install_context_quarantine` L112

## 调用方（谁 import 它）
- chapter_quality_gateway
- demand_semantic_contract
- narrative_contract
- outline_constraint_mixin
- quality_inspection_runtime
- writing_authorization_runtime
- writing_project_creation

## 它依赖的 core 模块
- authoring_meta_filter
- authoring_meta_runtime

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_quarantine.py
- tests/test_authoring_meta_runtime_guards.py
- tests/test_outline_reconciliation_gateway_wiring.py
