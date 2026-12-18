# 模块卡 · core/arc_beat_normalization

> 源: `core/arc_beat_normalization.py` · 36 行 · 卡生成于 mtime 1797006088
> 职责: 弧生成前的 beat 规范化：合并没有独立动作/信息变化的过渡碎片。

## 入口符号（行号定位用，禁止整读源码）
- def `is_transitional_fragment` L15
- def `merge_fragment_beats` L20

## 调用方（谁 import 它）
- plot_arc_generator

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_beat_budget.py
