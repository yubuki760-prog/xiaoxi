# 模块卡 · core/context_builder

> 源: `core/context_builder.py` · 2566 行 · 卡生成于 mtime 1797518137
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBuilder` L72
- def `_atomic_write_json` L67

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- atomic_write
- chapter_state_store
- character_mention_context
- character_repository
- config
- configurable_parameters
- context_character_lines_mixin
- context_external_injection_mixin
- context_knowledge_injection_mixin
- context_plan_progress_mixin

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `OUTLINE_DIR_NAME`

## 相关测试
- tests/test_arc_outline_fidelity.py
- tests/test_context_knowledge_injection_integrity.py
- tests/test_context_optional_import_exception.py
- tests/test_context_project_dir_bridge.py
- tests/test_context_project_dir_fallback.py
