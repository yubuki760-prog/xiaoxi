# 模块卡 · core/chapter_dirty_recovery

> 源: `core/chapter_dirty_recovery.py` · 44 行 · 卡生成于 mtime 1796627455
> 职责: 章节 state_dirty 补偿重放：只处理带事件/文件快照的可重建操作。

## 入口符号（行号定位用，禁止整读源码）
- def `replay_dirty_compensations` L9

## 调用方（谁 import 它）
- chapter_persistence_subscriber

## 它依赖的 core 模块
- chapter_persistence_subscriber
- project_persistence_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
