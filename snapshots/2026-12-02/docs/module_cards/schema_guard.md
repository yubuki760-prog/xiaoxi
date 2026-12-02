# 模块卡 · core/schema_guard

> 源: `core/schema_guard.py` · 142 行 · 卡生成于 mtime 1791751474
> 职责: core.schema_guard —— 外部数据 schema 失防统一治理（None 穿透防护契约）

## 入口符号（行号定位用，禁止整读源码）
- def `gget` L47
- def `glist` L59
- def `gstr` L72
- def `gnum` L86
- def `gdict` L112
- def `ensure_dict` L122
- def `is_blank` L137

## 调用方（谁 import 它）
- config
- version_registry
- version_sync
- xiaoxi_engine.pipeline.constraint_injector
- xiaoxi_engine.pipeline.response_parser
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.ollama_provider
- xiaoxi_engine.providers.openai_compat_provider

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
