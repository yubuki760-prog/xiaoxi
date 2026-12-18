# 模块卡 · core/quality_parse_penalties

> 源: `core/quality_parse_penalties.py` · 122 行 · 卡生成于 mtime 1797153176
> 职责: parse_scoring_result 的红线、读者体验与设定合规惩罚。

## 入口符号（行号定位用，禁止整读源码）
- def `_explicit_preventive_warning` L39
- def `_psr_apply_red_lines` L51
- def `_psr_reader_fatal_penalty` L69
- def `_psr_reader_complaints` L92
- def `_psr_reader_praises` L102
- def `_psr_apply_reader_experience` L110

## 调用方（谁 import 它）
- quality_scoring_rules

## 它依赖的 core 模块
- quality_evidence_guard
- quality_setting_penalties

## 读取的配置键
- （无）

## 相关测试
- tests/test_claim_quote_normalization.py
- tests/test_pronoun_warning_evidence.py
