# 模块卡 · core/refusal_recovery

> 源: `core/refusal_recovery.py` · 119 行 · 卡生成于 mtime 1796379150
> 职责: 合规拒答识别、恢复指引与连续拒答预算。

## 入口符号（行号定位用，禁止整读源码）
- class `RefusalRetryBudget` L68
- def `is_refusal_result` L46
- def `compliant_recovery_guide` L61

## 调用方（谁 import 它）
- ai_controller_helpers
- chapter_application_service
- chapter_generation_pipeline_mixin
- chapter_generation_validation_support
- chapter_quality_gateway
- task_executor

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_refusal_recovery.py
