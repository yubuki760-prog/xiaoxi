# 模块卡 · core/project_guidance_pack

> 源: `core/project_guidance_pack.py` · 408 行 · 卡生成于 mtime 1797395702
> 职责: core/project_guidance_pack.py —— 项目指导包（题材软化改革 P0 · L3 动态指导层）。

## 入口符号（行号定位用，禁止整读源码）
- def `_pack_path` L43
- def `_existing_pack_path` L49
- def `_normalize_str_list` L57
- def `_extract_json` L72
- def `_build_generation_prompt` L84
- def `_build_refresh_prompt` L103
- def `_call_llm_json` L111
- def `_merge_user_requests` L120
- def `_pack_from_llm_data` L125
- def `build_fallback_guidance_pack` L141
- def `build_guidance_pack` L159
- def `load_guidance_pack` L172
- def `save_guidance_pack` L185
- def `_guidance_field_lines` L201
- def `render_guidance_block` L220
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
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_author_directive_routing.py
- tests/test_author_prose_directives.py
- tests/test_genre_soften_p1.py
- tests/test_genre_soften_p3.py
- tests/test_project_guidance_input_resilience.py
