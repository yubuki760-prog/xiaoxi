# 模块卡 · core/writing_project_creation

> 源: `core/writing_project_creation.py` · 95 行 · 卡生成于 mtime 1796557976
> 职责: 写作中心结构化立项用例：跳过 LLM 抽取与二次确认，复用既有创建流水线。

## 入口符号（行号定位用，禁止整读源码）
- def `build_original_prompt` L7
- def `valid_spec` L19
- def `create_from_wizard` L27
- def `generate_requested_outline` L61
- def `finish_without_outline` L76

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin

## 它依赖的 core 模块
- project_guidance_pack

## 读取的配置键
- （无）

## 相关测试
- tests/test_project_creation_service.py
- tests/test_writing_project_closeout.py
