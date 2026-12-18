# 模块卡 · core/chapter_authorization_gate

> 源: `core/chapter_authorization_gate.py` · 50 行 · 卡生成于 mtime 1796819925
> 职责: 把写作授权拒绝适配为章节服务结果；不替代大纲质量门。

## 入口符号（行号定位用，禁止整读源码）
- def `generation_denial` L8
- def `batch_generation_denial` L20
- def `chapter_state_block` L32

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- chapter_application_service
- chapter_generation_state

## 它依赖的 core 模块
- writing_authorization_runtime
- writing_generation_permission

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
