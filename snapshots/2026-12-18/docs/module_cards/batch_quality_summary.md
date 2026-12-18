# 模块卡 · core/batch_quality_summary

> 源: `core/batch_quality_summary.py` · 58 行 · 卡生成于 mtime 1796731295
> 职责: 批次验收的纯数值语义：缺失/非法分数永不凑成 80 或 100。

## 入口符号（行号定位用，禁止整读源码）
- def `valid_chapter_scores` L8
- def `macro_score` L22
- def `format_macro_score` L27
- def `legacy_batch_summary` L34
- def `empty_batch_result` L43
- def `result_quality_passed` L52

## 调用方（谁 import 它）
- ai_controller_helpers

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_acceptance_payload.py
