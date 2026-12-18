# 模块卡 · core/character_voice_fingerprint

> 源: `core/character_voice_fingerprint.py` · 1487 行 · 卡生成于 mtime 1796721072
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `VoiceFingerprint` L61
- class `VoiceConfusionAlert` L92
- class `VoiceGuide` L110
- class `CharacterVoiceFingerprint` L129

## 调用方（谁 import 它）
- chapter_writing_planner
- content_quality_unifier
- context_character_lines_mixin
- quality_dimension_scoring_mixin

## 它依赖的 core 模块
- event_bus
- log_compat
- paths
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_character_voice_schema_compat.py
- tests/test_content_quality_unifier_voice.py
- tests/test_quality_density_voice_efficacy.py
