# 模块卡 · core/rejected_candidate_store

> 源: `core/rejected_candidate_store.py` · 66 行 · 卡生成于 mtime 1797338973
> 职责: 未通过章节稿的独立候选留存；不覆盖正式正文，也不写 accepted hash。

## 入口符号（行号定位用，禁止整读源码）
- def `_candidate_payload` L13
- def `preserve_rejected_candidate` L37

## 调用方（谁 import 它）
- chapter_generation_commit
- writing_results_assembly

## 它依赖的 core 模块
- chapter_result_records
- project_layout
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_project_failed_candidate_records.py
