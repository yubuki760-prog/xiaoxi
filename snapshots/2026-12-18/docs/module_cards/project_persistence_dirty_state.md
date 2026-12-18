# 模块卡 · core/project_persistence_dirty_state

> 源: `core/project_persistence_dirty_state.py` · 101 行 · 卡生成于 mtime 1797440435
> 职责: 项目 dirty 补偿日志的原子追加与逐项重放。

## 入口符号（行号定位用，禁止整读源码）
- def `mark_state_dirty` L12
- def `_read_ops` L42
- def `_replay_one` L53
- def `replay_dirty_state` L77

## 调用方（谁 import 它）
- project_persistence_manager

## 它依赖的 core 模块
- project_persistence_input_support

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
