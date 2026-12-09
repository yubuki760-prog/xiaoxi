# 模块卡 · core/temporary_rule_manager

> 源: `core/temporary_rule_manager.py` · 273 行 · 卡生成于 mtime 1796212816
> 职责: 按题材自梳理临时铁律 · 生命周期管理（T2）。

## 入口符号（行号定位用，禁止整读源码）
- def `_is_actionable_issue` L45
- def `store_path` L50
- def `global_archive_path` L57
- def `normalize_text` L62
- def `_core_text` L72
- def `_rule_id` L82
- def `_empty_store` L87
- def `load_store` L91
- def `save_store` L111
- def `extract_candidates` L124
- def `merge_candidates` L153
- def `_active_rules` L177
- def `build_injection_block` L182
- def `record_outcomes` L194
- def `apply_lifecycle` L214
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_application_service
- chapter_prompt_assembly_mixin

## 它依赖的 core 模块
- atomic_write
- fallback_trace

## 读取的配置键
- （无）

## 相关测试
- tests/test_temporary_rule_lifecycle.py
- tests/test_writing_context_contract.py
