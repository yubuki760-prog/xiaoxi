# 模块卡 · core/routing_contract

> 源: `core/routing_contract.py` · 306 行 · 卡生成于 mtime 1796474129
> 职责: 显式动作路由契约：请求、签名适配、失败分类与阶段轨迹。

## 入口符号（行号定位用，禁止整读源码）
- class `RouteCancelledError` L14
- class `ActionRequest` L19
- class `HandlerOutcome` L33
- class `RouteTrace` L262
- def `_parameter_kind` L50
- def `_candidate_kwargs` L58
- def `_binding_candidates` L68
- def `_prepare_prompt_binding` L97
- def `_named_field_binding` L119
- def `bind_handler_arguments` L142
- def `_classify_exception` L181
- def `invoke_handler` L197
- def `failure_result` L237

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_route_contract.py
