# 模块卡 · core/context_state_bridge

> 源: `core/context_state_bridge.py` · 82 行 · 卡生成于 mtime 1796656931
> 职责: 上下文与章节状态之间的窄桥：摘要投影和权威结尾读取。

## 入口符号（行号定位用，禁止整读源码）
- def `_store` L12
- def `_with_fact_snapshot` L17
- def `enrich_summaries` L27
- def `authoritative_ending_content` L61

## 调用方（谁 import 它）
- context_builder

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_context_state_bridge.py
- tests/test_projection_fact_rebuild.py
