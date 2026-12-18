# 模块卡 · core/quality_dimension_score

> 源: `core/quality_dimension_score.py` · 101 行 · 卡生成于 mtime 1796990261
> 职责: 单维度评分解析：缺失、占位、异常均不得伪装成有效分数。

## 入口符号（行号定位用，禁止整读源码）
- def `_invalid` L10
- def `_comment_invalid` L14
- def `_numeric_score` L24
- def `_valid_numeric_dimensions` L36
- def `_overall_confirms_ten_point_scale` L53
- def `_rescale_dimension` L66
- def `normalize_score_scale` L78
- def `parse_dimension_score` L93

## 调用方（谁 import 它）
- quality_check_envelope
- quality_check_envelope_support
- quality_scoring_rules

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
