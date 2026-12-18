# 模块卡 · core/output_versioning

> 源: `core/output_versioning.py` · 461 行 · 卡生成于 mtime 1797360046
> 职责: 输出版本管理子系统 V2 —— 时间戳命名、latest 链接、版本清理与元数据管理。

## 入口符号（行号定位用，禁止整读源码）
- class `VersionMetadata` L41
- class `VersionedOutputManager` L156
- def `_valid_component` L81
- def `build_versioned_output_paths` L89
- def `_file_sha256` L98
- def `link_latest` L111
- def `write_versioned_text` L144

## 调用方（谁 import 它）
- stock_news_report_output_mixin
- tests.test_p2_back_stage

## 它依赖的 core 模块
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_output_versioning_path_safety.py
- core/tests/test_p2_back_stage.py
