# 模块卡 · core/single_instance

> 源: `core/single_instance.py` · 170 行 · 卡生成于 mtime 1797501210
> 职责: GUI 单实例守卫 —— 防止直接运行 main.py 绕过启动器的重复启动拦截。

## 入口符号（行号定位用，禁止整读源码）
- def `_pid_alive` L35
- def `_process_create_ts` L60
- def `app_lock_path` L87
- def `_lock_pid` L93
- def `_read_lock` L107
- def `_is_pid_reused` L114
- def `acquire_app_lock` L129
- def `release_app_lock` L165

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_single_instance_guard.py
