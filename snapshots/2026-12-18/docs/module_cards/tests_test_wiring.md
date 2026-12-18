# 模块卡 · core/tests.test_wiring

> 源: `core/tests/test_wiring.py` · 92 行 · 卡生成于 mtime 1796922898
> 职责: Task 4 红测：真实挂点接入（ai_controller 注册落盘订阅方）。

## 入口符号（行号定位用，禁止整读源码）
- def `_read_source` L8
- def `_read_ai_ctrl` L14
- def `test_ai_controller_has_persistence_wiring` L20
- def `test_chapter_generated_payload_complete` L27
- def `test_persistence_module_uses_ppm_and_layout` L63
- def `test_chapter_completed_untouched` L74
- def `test_persistence_failure_does_not_break_flow` L83

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- chapter_accepted_effects

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_accepted_chapter_replay_guard.py
- tests/test_accepted_quality_reopen.py
- tests/test_ac_trace.py
- tests/test_adjacent_chapter_continuity.py
