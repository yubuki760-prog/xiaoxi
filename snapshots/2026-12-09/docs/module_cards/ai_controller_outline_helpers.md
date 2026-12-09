# 模块卡 · core/ai_controller_outline_helpers

> 源: `core/ai_controller_outline_helpers.py` · 237 行 · 卡生成于 mtime 1796470110
> 职责: AIController 大纲需求覆盖审计与初始化兜底辅助（等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_flatten_outline_text` L9
- def `_requirement_tokens` L45
- def `_requirement_keyphrases` L61
- def `_requirement_keyphrase_hit` L81
- def `_is_requirement_covered` L88
- def `_audit_outline_requirement_coverage` L108
- def `_build_fallback_initial_states` L141
- def `_audit_outline_req_active_one` L183
- def `_audit_outline_req_core_details` L193
- def `_audit_outline_req_dedupe` L198
- def `_audit_outline_req_classify` L210
- def `_audit_outline_req_forbidden_items` L221
- def `_audit_outline_req_violations` L228

## 调用方（谁 import 它）
- ai_controller
- project_creation_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
