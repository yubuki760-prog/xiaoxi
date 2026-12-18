# 模块卡 · core/writing_chat_command_route

> 源: `core/writing_chat_command_route.py` · 113 行 · 卡生成于 mtime 1797054766
> 职责: 聊天高置信写作命令路由：只拦截单一明确动作，统一交给 WritingCommandService。

## 入口符号（行号定位用，禁止整读源码）
- class `ChatCommandMatch` L10
- def `_normalize` L37
- def `_matches` L41
- def `_chapter_total` L45
- def `_range_match` L52
- def `_single_action` L62
- def `match_chat_command` L67
- def `pre_intent_route` L80
- def `route_chat_writing_command` L100

## 调用方（谁 import 它）
- ai_controller_routing_helpers

## 它依赖的 core 模块
- （无）

## 读取的配置键
- `WRITING_CENTER_ENABLED`

## 相关测试
- tests/test_writing_chat_command_route.py
