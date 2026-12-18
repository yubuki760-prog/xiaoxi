# 模块卡 · core/context_builder_ccs

> 源: `core/context_builder_ccs.py` · 727 行 · 卡生成于 mtime 1797141819
> 职责: ContextBuilder CCS 增强接入

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBuilderCCSMixin` L242
- class `_NoopGuard` L401
- def `get_module_meta` L227
- def `wrap_build_chapter_context` L426
- def `_inferred_field_state` L519
- def `_record_inferred_field_status` L532
- def `_detect_module_status_from_context` L550
- def `_module_manifest` L595
- def `_report_to_dict` L623
- def `enhance_context_builder` L656
- def `create_ccs_builder` L699

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- fallback_layer

## 它依赖的 core 模块
- context_completeness

## 读取的配置键
- （无）

## 相关测试
- tests/test_context_manifest.py
- tests/test_context_status_precedence.py
- tests/test_legacy_context_ccs.py
- tests/test_memory_chain_repair.py
