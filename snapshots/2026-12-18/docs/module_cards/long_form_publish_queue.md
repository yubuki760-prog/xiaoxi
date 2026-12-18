# 模块卡 · core/long_form_publish_queue

> 源: `core/long_form_publish_queue.py` · 181 行 · 卡生成于 mtime 1796824237
> 职责: 长篇章节发布队列。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterReleaseConstraint` L16
- class `ChapterReleaseBatch` L55
- class `ChapterReleaseQueue` L82
- def `build_release_queue` L105
- def `_would_violate` L161
- def `_normalize_chapter` L176

## 调用方（谁 import 它）
- post_generation_publish_summary

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_publish_validation_safety.py
- tests/test_novel_platform_publish_plugin.py
