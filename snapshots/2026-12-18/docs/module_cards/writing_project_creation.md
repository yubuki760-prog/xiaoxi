# 模块卡 · core/writing_project_creation

> 源: `core/writing_project_creation.py` · 153 行 · 卡生成于 mtime 1797404566
> 职责: 写作中心结构化立项用例：跳过 LLM 抽取与二次确认，复用既有创建流水线。

## 入口符号（行号定位用，禁止整读源码）
- def `build_original_prompt` L10
- def `valid_spec` L22
- def `create_from_wizard` L30
- def `generate_requested_outline` L81
- def `finish_without_outline` L103
- def `_existing_guidance_pack` L124
- def `_ensure_wizard_guidance_pack` L132

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin

## 它依赖的 core 模块
- authoring_meta_quarantine
- project_guidance_pack
- wizard_numeric_validation
- writing_authorization

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_quarantine.py
- tests/test_legacy_wizard_authorization.py
- tests/test_wizard_creation_flow.py
- tests/test_wizard_guidance_pack.py
- tests/test_writing_project_closeout.py
