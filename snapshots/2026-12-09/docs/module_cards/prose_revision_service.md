# 模块卡 · core/prose_revision_service

> 源: `core/prose_revision_service.py` · 147 行 · 卡生成于 mtime 1796743370
> 职责: N5 修订运行编排：短租约、重启后采纳、幂等重放与撤销。

## 入口符号（行号定位用，禁止整读源码）
- class `RevisionService` L19

## 调用方（谁 import 它）
- prose_local_revision

## 它依赖的 core 模块
- chapter_state_store
- prose_local_revision
- revision_quality_reevaluation

## 读取的配置键
- （无）

## 相关测试
- tests/test_revision_projection_export_e2e.py
- tests/test_revision_quality_reevaluation.py
