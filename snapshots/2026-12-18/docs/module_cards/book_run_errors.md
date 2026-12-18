# 模块卡 · core/book_run_errors

> 源: `core/book_run_errors.py` · 23 行 · 卡生成于 mtime 1797490101
> 职责: BookRun 异常层级：独立模块，供 book_run 与停止栅栏共用，避免循环导入。

## 入口符号（行号定位用，禁止整读源码）
- class `BookRunError` L6
- class `BookRunNotFoundError` L10
- class `BookRunStorageError` L14
- class `BookRunConflictError` L18
- class `BookRunLeaseError` L22

## 调用方（谁 import 它）
- book_run
- book_run_stop_fence

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
