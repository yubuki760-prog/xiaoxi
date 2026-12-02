# 模块卡 · core/outline_readiness_gate

> 源: `core/outline_readiness_gate.py` · 462 行 · 卡生成于 mtime 1791627413
> 职责: 【给后来者，重要！】引擎2：大纲就绪门禁（Outline Readiness Gate）

## 入口符号（行号定位用，禁止整读源码）
- class `GateResult` L64
- def `_is_usable_manager` L91
- def `_log_with` L105
- def `ensure_outline_ready` L111
- def `_pick_manager` L273
- def `_resolve_manager` L280
- def `_sync_project_dir` L321
- def `_safe_get_outline` L352
- def `_generate_outline` L365
- def `_required_chapters` L416
- def `_extend_capacity` L430

## 调用方（谁 import 它）
- chapter_generator
- health_check

## 它依赖的 core 模块
- authoritative_path_engine
- config
- fallback_trace
- outline_manager

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
