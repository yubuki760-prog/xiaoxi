# 模块卡 · core/writing_cli

> 源: `core/writing_cli.py` · 272 行 · 卡生成于 mtime 1797517713
> 职责: 写作中心 CLI 适配器；不导入 main，避免触发 GUI 前学习流程。

## 入口符号（行号定位用，禁止整读源码）
- class `WritingCLI` L64
- def `_parse_cli_args` L42
- def `_parse_writing_cli_args` L206
- def `_normalized_cli_args` L219
- def `_import_noise_guard` L226
- def `_run_lightweight_command` L230
- def `_run_controller_command` L240
- def `run_writing_cli` L249
- def `main` L267

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- config
- writing_cli_commands_mixin
- writing_command_service
- writing_project_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_benchmark.py
- tests/test_writing_cli.py
- tests/test_writing_launch_entry.py
