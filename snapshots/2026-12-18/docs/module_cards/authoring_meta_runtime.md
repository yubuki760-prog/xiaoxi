# 模块卡 · core/authoring_meta_runtime

> 源: `core/authoring_meta_runtime.py` · 169 行 · 卡生成于 mtime 1796979625
> 职责: 章节生成器运行时接点的元指令净化包装。

## 入口符号（行号定位用，禁止整读源码）
- def `_mark_wrapped` L16
- def `_install_builder_guard` L20
- def `_prompt_sources` L39
- def `_install_prompt_guard` L49
- def `_install_lore_guard` L75
- def `_install_deep_guard` L93
- def `_install_generate_guard` L110
- def `_install_lore_class_guard` L134
- def `install_context_quarantine` L156

## 调用方（谁 import 它）
- authoring_meta_quarantine

## 它依赖的 core 模块
- authoring_meta_filter
- lore_revelation_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_runtime_guards.py
