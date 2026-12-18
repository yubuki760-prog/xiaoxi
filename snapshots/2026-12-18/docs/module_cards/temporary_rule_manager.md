# 模块卡 · core/temporary_rule_manager

> 源: `core/temporary_rule_manager.py` · 373 行 · 卡生成于 mtime 1797355846
> 职责: 按题材自梳理临时铁律 · 生命周期管理（T2）。

## 入口符号（行号定位用，禁止整读源码）
- def `_is_actionable_issue` L46
- def `store_path` L51
- def `global_archive_path` L62
- def `normalize_text` L67
- def `_core_text` L77
- def `_rule_id` L87
- def `_empty_store` L92
- def `_safe_count` L96
- def `_genre_bucket` L104
- def `_rule_rows` L112
- def `_sanitize_rule` L118
- def `_sanitize_bucket` L132
- def `_sanitize_store` L148
- def `load_store` L165
- def `save_store` L191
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
