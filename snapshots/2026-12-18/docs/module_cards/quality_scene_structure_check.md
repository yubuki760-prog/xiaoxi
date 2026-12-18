# 模块卡 · core/quality_scene_structure_check

> 源: `core/quality_scene_structure_check.py` · 93 行 · 卡生成于 mtime 1797190497
> 职责: 主质检入口的确定性场景结构检查；只提供趋势分与提示，不做否决。

## 入口符号（行号定位用，禁止整读源码）
- def `_exemption_tag` L10
- def `_record_scene_report` L23
- def `_record_scene_error` L48
- def `run_scene_structure_check` L61
- def `apply_chapter_check_envelope` L85

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- narrative_structure_engine
- quality_check_envelope
- quality_fallback

## 读取的配置键
- （无）

## 相关测试
- tests/test_inspection_coverage.py
- tests/test_quality_scene_structure_check.py
