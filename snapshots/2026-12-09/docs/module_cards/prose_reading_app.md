# 模块卡 · core/prose_reading_app

> 源: `core/prose_reading_app.py` · 360 行 · 卡生成于 mtime 1796665210
> 职责: N6 自然阅读应用服务：把已签发命令接到真实冷读、修订与章节状态库。

## 入口符号（行号定位用，禁止整读源码）
- class `ReadingApplicationService` L26
- def `deterministic_idempotency_key` L358

## 调用方（谁 import 它）
- gui_prose_reading_dialog

## 它依赖的 core 模块
- chapter_state_store
- project_guidance_pack
- projection_rebuilders
- prose_author_directives
- prose_cold_reader
- prose_local_revision
- prose_preference_learning
- prose_preference_policy
- prose_reading_panel
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_prose_reading_app.py
- tests/test_prose_reading_context.py
