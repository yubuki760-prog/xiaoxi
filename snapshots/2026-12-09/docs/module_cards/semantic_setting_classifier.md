# 模块卡 · core/semantic_setting_classifier

> 源: `core/semantic_setting_classifier.py` · 2752 行 · 卡生成于 mtime 1796665876
> 职责: LLM 语义设定分类账本。

## 入口符号（行号定位用，禁止整读源码）
- class `SemanticSettingClassifier` L252
- def `_robust_extract_json` L240

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- novel_revision_manager
- project_creation_service

## 它依赖的 core 模块
- anachronism_filter
- config
- genre_awareness
- json_utils
- log_compat
- safe_exceptions
- safe_utils
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- tests/test_f6c_short_name_guard.py
- tests/test_f6_artifact_names.py
- tests/test_genre_soften_p3.py
