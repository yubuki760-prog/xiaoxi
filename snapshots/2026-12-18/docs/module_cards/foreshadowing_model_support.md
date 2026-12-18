# 模块卡 · core/foreshadowing_model_support

> 源: `core/foreshadowing_model_support.py` · 125 行 · 卡生成于 mtime 1797531960
> 职责: 伏笔记录模型的字段归一与旧存档默认值；不依赖具体模型类。

## 入口符号（行号定位用，禁止整读源码）
- def `_normalize_list` L30
- def `_normalize_int` L36
- def `_normalize_float` L46
- def `_normalize_metadata` L56
- def `_normalize_text` L60
- def `_normalize_optional_text` L64
- def `_normalized_field` L83
- def `_normalize_record` L90
- def `_legacy_record_values` L106

## 调用方（谁 import 它）
- foreshadowing_chain_model
- foreshadowing_models

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
