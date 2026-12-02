# 模块卡 · core/llm_cascade

> 源: `core/llm_cascade.py` · 592 行 · 卡生成于 mtime 1791627413
> 职责: LLM 多梯度降级（LLM Cascade Degradation, LCD）

## 入口符号（行号定位用，禁止整读源码）
- class `LLMQualityLevel` L55
- class `DegradationTrigger` L111
- class `LLMDegradationStep` L124
- class `LLMCascadeResult` L141
- class `LLMCascadeExecutor` L184
- def `create_llm_cascade` L499
- def `safe_llm_call` L536

## 调用方（谁 import 它）
- chapter_generation_cascade
- fallback_layer

## 它依赖的 core 模块
- capability_degradation

## 读取的配置键
- （无）

## 相关测试
- tests/test_llm_cascade.py
