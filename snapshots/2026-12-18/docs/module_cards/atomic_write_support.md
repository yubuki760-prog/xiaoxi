# 模块卡 · core/atomic_write_support

> 源: `core/atomic_write_support.py` · 50 行 · 卡生成于 mtime 1797502005
> 职责: 原子写支撑件：底层失败原因登记、唯一 tmp 命名、严格写入异常。

## 入口符号（行号定位用，禁止整读源码）
- class `AtomicWriteError` L12
- def `last_atomic_write_error` L20
- def `last_write_exc` L25
- def `record_write_failure` L30
- def `clear_write_failure` L37
- def `tmp_path_for` L43

## 调用方（谁 import 它）
- safe_utils

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
