# 模块卡 · core/gui

> 源: `core/gui.py` · 3224 行 · 卡生成于 mtime 1792299596
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `CompleteAssistantGUI` L139
- def `_asset_path` L37
- def `_load_avatar` L56
- def `_apply_button_hover` L128

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- config
- gui_quick_actions
- macro_recorder
- model_connection_dialog
- paths
- plugin_manager
- safe_exceptions
- shutdown_manager
- xiaoxi_engine

## 读取的配置键
- `BASE_DIR`
- `LLM_PROVIDER`
- `LOCAL_GGUF_MODEL_PATH`
- `LOCAL_LLM_BASE_URL`
- `MODEL_NAME`
- `OLLAMA_BASE_URL`
- `OPENAI_COMPATIBLE_MODEL`

## 相关测试
- tests/test_a8_e0202_e0203_guards.py
- tests/test_no_duplicate_definitions.py
- tests/test_p03_exec_guard.py
- test_50w/test_gui_restore.py
