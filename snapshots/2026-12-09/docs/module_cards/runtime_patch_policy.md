# 模块卡 · core/runtime_patch_policy

> 源: `core/runtime_patch_policy.py` · 164 行 · 卡生成于 mtime 1791766999
> 职责: 运行时补丁策略层 —— 把「自我补丁门」纪律写死为可执行代码（P1-P7）。

## 入口符号（行号定位用，禁止整读源码）
- class `PatchLevel` L39
- class `PolicyVerdict` L46
- class `ErrorSignature` L52
- class `PolicyDecision` L83
- class `RuntimePatchPolicy` L90

## 调用方（谁 import 它）
- self_patch_gate

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_runtime_patch_policy.py
- tests/test_self_patch_gate.py
- tests/test_self_patch_gate_e2e.py
