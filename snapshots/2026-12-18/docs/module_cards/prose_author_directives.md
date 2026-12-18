# 模块卡 · core/prose_author_directives

> 源: `core/prose_author_directives.py` · 283 行 · 卡生成于 mtime 1796922006
> 职责: 作者文风指令的轻量解析与章节作用域选择。

## 入口符号（行号定位用，禁止整读源码）
- class `ParsedAuthorDirective` L40
- def `_cn_to_int` L63
- def `_scope_clarify` L79
- def `_next_n_scope` L86
- def `_current_chapter_scope` L95
- def `_chapter_scope` L106
- def `infer_directive_topic` L142
- def `_is_style_change_request` L157
- def `parse_author_directive` L176
- def `directive_applies` L206
- def `_priority` L226
- def `select_active_directives` L236
- def `render_active_directives` L255
- def `directive_revoke_target` L273

## 调用方（谁 import 它）
- ai_controller_routing_helpers
- chapter_prompt_assembly_mixin
- chapter_prompt_context_mixin
- prose_reading_app

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_author_directive_routing.py
- tests/test_author_prose_directives.py
- tests/test_legacy_author_directives_validation.py
- tests/test_prose_reading_context.py
