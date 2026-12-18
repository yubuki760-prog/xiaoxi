# 模块卡 · core/prose_preference_learning

> 源: `core/prose_preference_learning.py` · 205 行 · 卡生成于 mtime 1797325742
> 职责: N8 项目级显式偏好：JSONL 追加、限长摘录、禁用/删除/清空。

## 入口符号（行号定位用，禁止整读源码）
- def `preferences_path` L17
- def `_bounded` L23
- def `_enabled` L27
- def `_read_raw` L35
- def `_valid_entry` L41
- def `list_preferences` L45
- def `_write_entries` L57
- def `remember_preference` L86
- def `disable_preference` L124
- def `delete_preference` L141
- def `clear_project` L156
- def `rebuild_preference_index` L164
- def `migrate_abstract_preferences` L172
- def `render_preference_context` L193

## 调用方（谁 import 它）
- chapter_prompt_context_mixin
- gui_prose_settings
- prose_reading_app

## 它依赖的 core 模块
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_gui_prose_settings.py
- tests/test_legacy_prose_preference_duplicates.py
- tests/test_prose_preference_corrupt_rows.py
- tests/test_prose_preference_learning.py
- tests/test_prose_preference_legacy_integration.py
