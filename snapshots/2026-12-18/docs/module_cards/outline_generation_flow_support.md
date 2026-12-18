# 模块卡 · core/outline_generation_flow_support

> 源: `core/outline_generation_flow_support.py` · 181 行 · 卡生成于 mtime 1796747491
> 职责: 大纲生成阶段的目录解析、manager 初始化、降级与成功后处理辅助。

## 入口符号（行号定位用，禁止整读源码）
- def `_outline_offline_fallback` L21
- def `_outline_fetch_plan_hint` L55
- def `_outline_resolve_project_dir` L67
- def `_outline_resolve_dir_core` L80
- def `_outline_finalize_project_dir` L103
- def `_outline_ensure_manager` L121
- def `_outline_gen_except_fallback` L145
- def `_outline_post_generate` L156

## 调用方（谁 import 它）
- ai_controller_outline_support
- outline_application_service

## 它依赖的 core 模块
- authoritative_path_engine
- degradation_contract
- enhanced_event_bus
- lore_revelation_manager
- offline_fallback_engine
- outline_manager
- project_path_manager
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
