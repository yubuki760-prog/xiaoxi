# 模块卡 · core/chapter_rewrite_convergence

> 源: `core/chapter_rewrite_convergence.py` · 159 行 · 卡生成于 mtime 1797321209
> 职责: 判断重写是否实质修复：正文相似度与原问题持续性，而非只看分数。

## 入口符号（行号定位用，禁止整读源码）
- def `body_text` L17
- def `content_similarity` L26
- def `_issue_text` L33
- def `_actionable` L38
- def `_matching_issue` L43
- def `persistent_issues` L57
- def `_coverage_regressed` L65
- def `_rewrite_improved` L72
- def `assess_rewrite_round` L86
- def `_coverage_value` L128
- def `rewrite_convergence` L136

## 调用方（谁 import 它）
- chapter_quality_gateway_rewrite

## 它依赖的 core 模块
- chapter_length_completion_plan

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_length_completion_plan.py
- tests/test_rewrite_improvement_hard_guards.py
