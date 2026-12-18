# 模块卡 · core/schema_guard

> 源: `core/schema_guard.py` · 146 行 · 卡生成于 mtime 1796840497
> 职责: core.schema_guard —— 外部数据 schema 失防统一治理（None 穿透防护契约）

## 入口符号（行号定位用，禁止整读源码）
- def `gget` L48
- def `glist` L60
- def `gstr` L73
- def `gnum` L87
- def `gdict` L116
- def `ensure_dict` L126
- def `is_blank` L141

## 调用方（谁 import 它）
- config
- version_registry
- version_sync
- xiaoxi_engine.pipeline.constraint_injector

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_schema_guard.py
