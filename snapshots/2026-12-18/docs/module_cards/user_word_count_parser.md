# 模块卡 · core/user_word_count_parser

> 源: `core/user_word_count_parser.py` · 126 行 · 卡生成于 mtime 1797401618
> 职责: 需求文本中的字数语义提取：区分总量、每章字数与章数/章范围。

## 入口符号（行号定位用，禁止整读源码）
- def `_cn_to_int` L21
- def `parse_word_quantity` L26
- def `word_count_candidates` L41
- def `is_total_word_count_request` L62
- def `is_writing_word_count_context` L66
- def `_explicit_total_count` L71
- def `_shared_total_count` L82
- def `_per_chapter_count` L90
- def `extract_word_count_target` L102

## 调用方（谁 import 它）
- user_demand_parser
- user_demand_word_count

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
