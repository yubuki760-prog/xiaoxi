# 模块卡 · core/learning_loop_validator

> 源: `core/learning_loop_validator.py` · 409 行 · 卡生成于 mtime 1796824293
> 职责: 筱溪学习闭环正确性校验器 V2 —— 可配置验证规则、异常分类与自动修复建议。

## 入口符号（行号定位用，禁止整读源码）
- class `AnomalyType` L42
- class `FieldValidationRule` L57
- class `LearningLoopValidator` L116

## 调用方（谁 import 它）
- stock_all_a_scan_mixin
- stock_news_report_output_mixin
- stock_review_operations_mixin

## 它依赖的 core 模块
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_publish_validation_safety.py
