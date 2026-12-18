# 模块卡 · core/chapter_acceptance_receipt

> 源: `core/chapter_acceptance_receipt.py` · 127 行 · 卡生成于 mtime 1797161889
> 职责: 运行器与导出共用的章节 accepted 回执核验；不以正文存在代替提交成功。

## 入口符号（行号定位用，禁止整读源码）
- def `body_sha256` L14
- def `read_json` L18
- def `_accepted_state_failure` L26
- def `_read_body_and_digest` L40
- def `_state_metadata` L56
- def `_missing_projection_artifacts` L62
- def `_finish_accepted_receipt` L67
- def `inspect_chapter_receipt` L95

## 调用方（谁 import 它）
- milestone_source_visibility

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_acceptance_receipt.py
