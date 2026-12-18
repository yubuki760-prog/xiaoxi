# 模块卡 · core/dynamic_narrative_profile

> 源: `core/dynamic_narrative_profile.py` · 220 行 · 卡生成于 mtime 1796964796
> 职责: 动态叙事画像生成器。

## 入口符号（行号定位用，禁止整读源码）
- class `DynamicNarrativeProfileBuilder` L24
- def `_extract_json` L17
- def `_dn_finite_weight` L156
- def `_dn_apply_weight_directives` L165
- def `_dn_apply_checkpoints` L186
- def `_dn_normalize_weights` L197
- def `apply_profile_to_dimensions` L211

## 调用方（谁 import 它）
- ai_controller_runtime_support
- chapter_writing_planner
- quality_scoring_rules

## 它依赖的 core 模块
- json_utils
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_dynamic_narrative_profile.py
