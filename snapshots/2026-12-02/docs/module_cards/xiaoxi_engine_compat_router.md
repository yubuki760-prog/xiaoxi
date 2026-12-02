# 模块卡 · core/xiaoxi_engine.compat_router

> 源: `core/xiaoxi_engine/compat_router.py` · 119 行 · 卡生成于 mtime 1792079337
> 职责: 兼容路由层（compat_20261012）：进程内 GGUF 承载不了当前模型时的显式降级路由。

## 入口符号（行号定位用，禁止整读源码）
- def `reset` L28
- def `effective_override` L36
- def `note_capability_miss` L42
- def `_decide` L61
- def `_tag_for_path` L91

## 调用方（谁 import 它）
- xiaoxi_engine.registry

## 它依赖的 core 模块
- ollama_service
- xiaoxi_engine.pipeline.local_llm_server

## 读取的配置键
- `LOCAL_GGUF_COMPAT_ROUTE`
- `LOCAL_GGUF_MODEL_PATH`

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
