# 模块卡 · core/outline_single_volume_mixin

> 源: `core/outline_single_volume_mixin.py` · 331 行 · 卡生成于 mtime 1797237112
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `OutlineSingleVolumeMixin` L54
- def `_render_text_list` L16
- def `_render_volume_section` L26

## 调用方（谁 import 它）
- outline_manager

## 它依赖的 core 模块
- config
- llm_utils
- progress_bar
- safe_utils

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `ENABLE_HIERARCHICAL_OUTLINE`
- `MAX_JSON_TOKENS`
- `VOLUME_ONLY_OUTLINE`
- `VOLUME_SPLIT_THRESHOLD`

## 相关测试
- tests/test_volume_outline_render_integrity.py
