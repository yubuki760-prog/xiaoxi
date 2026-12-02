# 模块卡 · core/xiaoxi_engine.pipeline.response_parser

> 源: `core/xiaoxi_engine/pipeline/response_parser.py` · 72 行 · 卡生成于 mtime 1792079338
> 职责: ResponseParser —— 五工序之一（回执解析，对等旧版 config L764-780 三级解析链）。

## 入口符号（行号定位用，禁止整读源码）
- def `extract_content` L12
- def `parse_result` L28

## 调用方（谁 import 它）
- xiaoxi_engine.pipeline.facade

## 它依赖的 core 模块
- schema_guard

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
