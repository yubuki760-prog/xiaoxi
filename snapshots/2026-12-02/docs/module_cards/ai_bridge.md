# 模块卡 · core/ai_bridge

> 源: `core/ai_bridge.py` · 596 行 · 卡生成于 mtime 1791627413
> 职责: AI 助手桥接层 (AI Bridge)

## 入口符号（行号定位用，禁止整读源码）
- def `_extract_task_from_messages` L34
- def `_is_json_request` L49
- def `_is_outline_request` L58
- def `_is_chapter_request` L65
- def `_is_quality_check_request` L72
- def `_is_setting_extraction_request` L79
- def `process_bridge_request` L86
- def `_generate_outline_response` L122
- def `_generate_chapter_response` L259
- def `_generate_quality_check_response` L368
- def `_generate_setting_extraction_response` L425
- def `_generate_general_response` L451
- def `format_ollama_response` L480
- def `format_ollama_error` L498
- def `start_bridge_server` L508
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_bridge_server

## 它依赖的 core 模块
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
