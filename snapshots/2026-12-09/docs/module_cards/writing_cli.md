# 模块卡 · core/writing_cli

> 源: `core/writing_cli.py` · 240 行 · 卡生成于 mtime 1796566835
> 职责: 写作中心 CLI 适配器；不导入 main，避免触发 GUI 前学习流程。

## 入口符号（行号定位用，禁止整读源码）
- class `WritingCLI` L19
- def `run_writing_cli` L213
- def `main` L235

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- config
- writing_command_service
- writing_project_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_benchmark.py
- tests/test_writing_cli.py
- tests/test_writing_launch_entry.py
