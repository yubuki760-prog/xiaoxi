# 模块卡 · core/xiaoxi_engine.pipeline.facade

> 源: `core/xiaoxi_engine/pipeline/facade.py` · 166 行 · 卡生成于 mtime 1792079338
> 职责: EngineFacade —— 五工序管道门面（E4：全项目网络出口的唯一内脏）。

## 入口符号（行号定位用，禁止整读源码）
- class `EngineFacade` L27
- def `get_engine_facade` L159

## 调用方（谁 import 它）
- xiaoxi_engine
- xiaoxi_engine.pipeline

## 它依赖的 core 模块
- user_constraint_ledger
- xiaoxi_engine.pipeline.constraint_injector
- xiaoxi_engine.pipeline.param_mapper
- xiaoxi_engine.pipeline.response_parser

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
