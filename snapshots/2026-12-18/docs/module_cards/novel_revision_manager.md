# 模块卡 · core/novel_revision_manager

> 源: `core/novel_revision_manager.py` · 547 行 · 卡生成于 mtime 1797408971
> 职责: 小说工程修订管理器。

## 入口符号（行号定位用，禁止整读源码）
- class `NovelRevisionManager` L37
- def `_extract_json` L30

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- json_utils
- log_compat
- safe_utils
- semantic_setting_classifier

## 读取的配置键
- `DOWNSTREAM_COMPAT_PATCH_ENABLED`
- `OUTLINE_REVISION_ENABLED`
- `REVISION_SNAPSHOT_ENABLED`
- `SETTING_EXTRACTION_HISTORY_LIMIT`
- `SETTING_REVISION_ENABLED`

## 相关测试
- tests/test_full_feature_implementation_matrix.py
- tests/test_novel_revision_input_resilience.py
- tests/test_outline_incremental_revision.py
- tests/test_project_integrity_contract.py
