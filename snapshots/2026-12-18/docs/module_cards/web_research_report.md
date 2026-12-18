# 模块卡 · core/web_research_report

> 源: `core/web_research_report.py` · 698 行 · 卡生成于 mtime 1797409373
> 职责: 网页研究报告生成模块。

## 入口符号（行号定位用，禁止整读源码）
- class `WebResearchRequest` L35
- class `SourceResult` L43
- class `WebResearchReportResult` L52
- class `WebFetcher` L126
- class `WebContentExtractor` L157
- class `SearchProvider` L190
- class `ReportSynthesizer` L277
- class `HtmlReportWriter` L361
- class `WebResearchReportService` L475
- def `extract_urls` L62
- def `_remove_urls` L72
- def `_clean_query` L76
- def `_clean_url_mode_query` L86
- def `parse_web_research_request` L92
- def `is_web_research_report_prompt` L103
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_actions_mixin
- ai_controller_routing_helpers

## 它依赖的 core 模块
- config
- knowledge_manager
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_feature_readiness_evidence_semantics.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_web_research_creation_routing.py
- tests/test_web_research_report_resilience.py
- tests/test_web_research_search_errors.py
