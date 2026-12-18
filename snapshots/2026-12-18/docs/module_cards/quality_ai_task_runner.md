# 模块卡 · core/quality_ai_task_runner

> 源: `core/quality_ai_task_runner.py` · 70 行 · 卡生成于 mtime 1796989781
> 职责: AI 质检任务执行：总超时必须返回未评估，不得在 with 退出时继续等待。

## 入口符号（行号定位用，禁止整读源码）
- def `unavailable` L9
- def `_task_error` L16
- def `_mark_timeouts` L26
- def `run_task_group` L38

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_ai_task_runner.py
