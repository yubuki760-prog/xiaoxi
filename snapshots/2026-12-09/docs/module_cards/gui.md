# 模块卡 · core/gui

> 源: `core/gui.py` · 3278 行 · 卡生成于 mtime 1796633420
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `CompleteAssistantGUI` L140
- def `_asset_path` L38
- def `_load_avatar` L57
- def `_apply_button_hover` L129

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- config
- gui_quick_actions
- gui_writing_center_mount
- macro_recorder
- model_connection_dialog
- paths
- plugin_manager
- safe_exceptions
- shutdown_manager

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
- tests/test_architecture_contract.py
- tests/test_arch_dep_graph.py
- tests/test_gui_generation_controls.py
- tests/test_gui_model_size_status.py
