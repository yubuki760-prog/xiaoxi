# 模块卡 · core/writing_state_transitions

> 源: `core/writing_state_transitions.py` · 72 行 · 卡生成于 mtime 1796813621
> 职责: 创作阶段的合法状态推进路径；不替代 PSM 的身份、审计与前置条件检查。

## 入口符号（行号定位用，禁止整读源码）
- def `transition_path` L22
- def `_special_path` L40
- def `_path_for_known_states` L50
- def `advance_lifecycle` L58

## 调用方（谁 import 它）
- outline_confirmation_guard
- project_creation_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
