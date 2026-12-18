# 模块卡 · core/prose_revision_commands

> 源: `core/prose_revision_commands.py` · 130 行 · 卡生成于 mtime 1796743370
> 职责: 阅读面板修订命令编排：生成 diff、采纳、撤销与幂等回执重试。

## 入口符号（行号定位用，禁止整读源码）
- def `prepare_revision` L13
- def `adoption_blocker` L59
- def `adopt_revision` L75
- def `revert_revision` L104

## 调用方（谁 import 它）
- prose_reading_app

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store
- prose_local_revision

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
