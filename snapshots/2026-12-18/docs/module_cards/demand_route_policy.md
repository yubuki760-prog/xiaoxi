# 模块卡 · core/demand_route_policy

> 源: `core/demand_route_policy.py` · 152 行 · 卡生成于 mtime 1797404938
> 职责: 需求预解析后的本地动作与置信度路由策略；不负责解析和异常回退。

## 入口符号（行号定位用，禁止整读源码）
- def `warning_messages` L13
- def `is_generic_chat_clarification` L20
- def `only_pure_local_actions` L31
- def `run_pure_local_action_before_clarification` L37
- def `demand_type_and_confidence` L52
- def `_has_positive_word_count` L68
- def `is_task_bearing_uncertain_prompt` L76
- def `_is_generic_uncertain_chat` L91
- def `_route_generic_chat` L100
- def `bypass_freeform_for_explicit_chapter_continuation` L114
- def `route_parsed_demand` L126

## 调用方（谁 import 它）
- ai_controller_demand_helpers

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_action_chat_routing.py
