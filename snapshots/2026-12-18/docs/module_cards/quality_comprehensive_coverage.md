# 模块卡 · core/quality_comprehensive_coverage

> 源: `core/quality_comprehensive_coverage.py` · 117 行 · 卡生成于 mtime 1796902290
> 职责: 综合 LLM 终审的全文覆盖与分块合并契约。

## 入口符号（行号定位用，禁止整读源码）
- def `review_plan` L15
- def `_partition_chunks` L22
- def `_collect_chunk_lists` L39
- def `_coverage_ratio` L51
- def `_failure_issues` L57
- def `_build_merged_payload` L61
- def `merge_comprehensive_chunks` L92

## 调用方（谁 import 它）
- quality_inspection_runtime

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_comprehensive_coverage.py
