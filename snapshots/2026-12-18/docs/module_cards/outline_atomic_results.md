# 模块卡 · core/outline_atomic_results

> 源: `core/outline_atomic_results.py` · 267 行 · 卡生成于 mtime 1797436703
> 职责: 章纲场景的原子结果审查：避免整段 key_scene 全有或全无。

## 入口符号（行号定位用，禁止整读源码）
- def `_clauses` L30
- def `_scene_obligations` L46
- def `atomic_obligations` L56
- def `_atomic_matches` L68
- def `_group_of` L87
- def `_semantic_winner` L94
- def `_semantic_matches` L108
- def `_classify_atomic` L117
- def `_completed_record` L143
- def `_collect_atomic_rows` L153
- def `_uncovered_atomic` L172
- def `_atomic_payload` L179
- def `adjudicate_atomic_results` L213
- def `atomic_task_if_applicable` L235
- def `check_atomic_results_ai` L245
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- outline_required_results

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_atomic_results.py
