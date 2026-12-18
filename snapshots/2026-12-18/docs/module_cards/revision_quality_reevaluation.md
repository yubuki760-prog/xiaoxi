# 模块卡 · core/revision_quality_reevaluation

> 源: `core/revision_quality_reevaluation.py` · 143 行 · 卡生成于 mtime 1796917716
> 职责: 修订后按 accepted hash 复评，并持久化独立 envelope 回执。

## 入口符号（行号定位用，禁止整读源码）
- def `default_chapter_evaluator` L14
- def `_bind_comprehensive_model` L40
- def `_revision_model_caller` L64
- def `_receipt_path` L79
- def `reevaluate_accepted_revision` L83

## 调用方（谁 import 它）
- prose_revision_service

## 它依赖的 core 模块
- chapter_quality_gateway
- quality_inspector
- quality_scoring_rules

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_quality_rewrite_evidence.py
- tests/test_revision_quality_reevaluation.py
