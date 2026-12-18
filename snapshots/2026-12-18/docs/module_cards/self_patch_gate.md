# 模块卡 · core/self_patch_gate

> 源: `core/self_patch_gate.py` · 252 行 · 卡生成于 mtime 1791752886
> 职责: 自我补丁门 —— 兜底前的一次自我修复机会（L1 参数级 / L2 预审模板）。

## 入口符号（行号定位用，禁止整读源码）
- class `PatchOutcome` L44
- class `SelfPatchGate` L55
- def `get_self_patch_gate` L245

## 调用方（谁 import 它）
- patch_orchestrator

## 它依赖的 core 模块
- fallback_trace
- patch_receiver
- paths
- runtime_patch_policy

## 读取的配置键
- （无）

## 相关测试
- tests/test_self_patch_gate.py
- tests/test_self_patch_gate_e2e.py
- tests/test_self_patch_gate_wiring.py
