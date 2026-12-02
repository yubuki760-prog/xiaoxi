# 模块卡 · core/xiaoxi_engine.pipeline.param_mapper

> 源: `core/xiaoxi_engine/pipeline/param_mapper.py` · 50 行 · 卡生成于 mtime 1791834932
> 职责: 工序2 参数映射 —— LLM 参数 -> 各 Provider 传输参数的唯一换算点。

## 入口符号（行号定位用，禁止整读源码）
- def `ctx_window_for` L11
- def `to_ollama_options` L22
- def `to_openai_params` L48

## 调用方（谁 import 它）
- xiaoxi_engine.pipeline.facade
- xiaoxi_engine.providers.ollama_provider

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
