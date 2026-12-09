# 模块卡 · core/post_generation_publish_summary

> 源: `core/post_generation_publish_summary.py` · 146 行 · 卡生成于 mtime 1791624515
> 职责: 小说完稿后的发布总结。

## 入口符号（行号定位用，禁止整读源码）
- class `PostGenerationPublishSummary` L18
- def `build_post_generation_publish_summary` L47
- def `validate_summary_ready_for_upload` L78
- def `validate_summary_consistency` L89
- def `_summary_evidence_terms` L109
- def `_build_introduction` L122
- def `_normalize_chapter` L139

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- cover_generation_job
- long_form_publish_queue
- novel_publish_metadata
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_novel_platform_publish_plugin.py
