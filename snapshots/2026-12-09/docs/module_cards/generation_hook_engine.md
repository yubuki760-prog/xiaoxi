# 模块卡 · core/generation_hook_engine

> 源: `core/generation_hook_engine.py` · 2413 行 · 卡生成于 mtime 1796378618
> 职责: 生成Hook引擎 - 版本 1.35.00

## 入口符号（行号定位用，禁止整读源码）
- class `HookPoint` L75
- class `HookExecutionStatus` L92
- class `HookExecutionRecord` L105
- class `HookContext` L128
- class `GenerationHook` L209
- class `SystemPromptEnhancerHook` L366
- class `PreGenerationTechniqueHook` L673
- class `PostGenerationStyleHook` L998
- class `EnhancedShowDontTellHook` L1255
- class `InpaintingGuidanceHook` L1583
- class `GenerationHookEngine` L1884
- def `_load_context_guidance_pack` L344
- def `get_generation_hook_engine` L2379
- def `create_hook_engine_with_defaults` L2399

## 调用方（谁 import 它）
- v35_ultimate_enhancer

## 它依赖的 core 模块
- project_guidance_pack

## 读取的配置键
- （无）

## 相关测试
- tests/test_genre_soften_p1.py
