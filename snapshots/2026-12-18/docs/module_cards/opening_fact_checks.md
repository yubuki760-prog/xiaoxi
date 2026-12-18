# 模块卡 · core/opening_fact_checks

> 源: `core/opening_fact_checks.py` · 81 行 · 卡生成于 mtime 1796986346
> 职责: 首章已知事实的高精度检查；不猜测未提供的人物性别。

## 入口符号（行号定位用，禁止整读源码）
- def `_pronoun_conflict_window` L8
- def `opening_identity_findings` L45
- def `attach_opening_identity_findings` L69

## 调用方（谁 import 它）
- arc_chapter_rewrite
- quality_claim_semantics
- quality_opening_check_mixin

## 它依赖的 core 模块
- opening_reader_contract

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_identity_fact_checks.py
- tests/test_pronoun_evidence_regression.py
