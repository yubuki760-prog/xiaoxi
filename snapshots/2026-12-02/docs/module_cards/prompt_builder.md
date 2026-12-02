# 模块卡 · core/prompt_builder

> 源: `core/prompt_builder.py` · 331 行 · 卡生成于 mtime 1791766999
> 职责: Prompt 构建器 —— 动态模板与上下文感知版。

## 入口符号（行号定位用，禁止整读源码）
- class `PromptTemplate` L16
- class `PromptRegistry` L43
- class `PromptBuilder` L140
- def `get_default_registry` L316
- def `get_prompt_builder` L321
- def `render_prompt` L326

## 调用方（谁 import 它）
- enhanced_outline_generator

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_extreme_boundary_stress.py
- tests/test_memory_chain_repair.py
