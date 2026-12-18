# 模块卡 · core/xiaoxi_engine.pipeline.facade

> 源: `core/xiaoxi_engine/pipeline/facade.py` · 139 行 · 卡生成于 mtime 1797328367
> 职责: EngineFacade —— 五工序管道门面（E4：全项目网络出口的唯一内脏）。

## 入口符号（行号定位用，禁止整读源码）
- class `EngineFacade` L25
- def `get_engine_facade` L131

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
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
