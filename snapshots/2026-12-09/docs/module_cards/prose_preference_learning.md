# 模块卡 · core/prose_preference_learning

> 源: `core/prose_preference_learning.py` · 179 行 · 卡生成于 mtime 1796570075
> 职责: N8 项目级显式偏好：JSONL 追加、限长摘录、禁用/删除/清空。

## 入口符号（行号定位用，禁止整读源码）
- def `preferences_path` L17
- def `_bounded` L23
- def `_enabled` L27
- def `_read_raw` L35
- def `list_preferences` L41
- def `_write_valid` L53
- def `remember_preference` L69
- def `disable_preference` L105
- def `delete_preference` L116
- def `clear_project` L130
- def `rebuild_preference_index` L138
- def `migrate_abstract_preferences` L146
- def `render_preference_context` L167

## 调用方（谁 import 它）
- chapter_prompt_context_mixin
- gui_prose_settings
- prose_reading_app

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_gui_prose_settings.py
- tests/test_prose_preference_learning.py
