# 模块卡 · core/project_guidance_pack

> 源: `core/project_guidance_pack.py` · 394 行 · 卡生成于 mtime 1796536915
> 职责: core/project_guidance_pack.py —— 项目指导包（题材软化改革 P0 · L3 动态指导层）。

## 入口符号（行号定位用，禁止整读源码）
- def `_pack_path` L41
- def `_normalize_str_list` L47
- def `_extract_json` L60
- def `_build_generation_prompt` L72
- def `_build_refresh_prompt` L91
- def `_call_llm_json` L99
- def `_merge_user_requests` L108
- def `_pack_from_llm_data` L113
- def `build_fallback_guidance_pack` L129
- def `build_guidance_pack` L147
- def `load_guidance_pack` L160
- def `save_guidance_pack` L173
- def `_guidance_field_lines` L189
- def `render_guidance_block` L208
- def `_merge_constraint_additions` L228
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_routing_helpers
- chapter_prompt_assembly_mixin
- chapter_prompt_context_mixin
- generation_hook_engine
- project_creation_service
- prose_reading_app
- quality_ai_consistency_mixin
- writing_project_creation

## 它依赖的 core 模块
- config
- fallback_trace
- json_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_author_directive_routing.py
- tests/test_author_prose_directives.py
- tests/test_genre_soften_p1.py
- tests/test_genre_soften_p3.py
- tests/test_project_guidance_pack.py
