# 模块卡 · core/llm_cascade

> 源: `core/llm_cascade.py` · 607 行 · 卡生成于 mtime 1797402140
> 职责: LLM 多梯度降级（LLM Cascade Degradation, LCD）

## 入口符号（行号定位用，禁止整读源码）
- class `LLMQualityLevel` L57
- class `DegradationTrigger` L113
- class `LLMDegradationStep` L126
- class `LLMCascadeResult` L143
- class `LLMCascadeExecutor` L186
- def `create_llm_cascade` L510
- def `safe_llm_call` L547

## 调用方（谁 import 它）
- chapter_generation_cascade
- fallback_layer

## 它依赖的 core 模块
- capability_degradation
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_llm_cascade.py
