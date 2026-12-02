# 模块卡 · core/chapter_persistence_subscriber

> 源: `core/chapter_persistence_subscriber.py` · 524 行 · 卡生成于 mtime 1791905192
> 职责: 章节落盘订阅方（核心：单章六件套批量事务落盘）。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterPersistenceSubscriber` L280
- def `generate_recap` L37
- def `build_chapter_json` L123
- def `build_quality_report_md` L156
- def `build_annotation_notes_md` L231
- def `register` L508

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- fallback_trace
- project_layout
- project_persistence_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_generate_chapter_result_contract.py
- core/tests/test_chapter_persistence.py
- core/tests/test_defect_regressions.py
- core/tests/test_full_project_e2e.py
- core/tests/test_multi_project_isolation.py
