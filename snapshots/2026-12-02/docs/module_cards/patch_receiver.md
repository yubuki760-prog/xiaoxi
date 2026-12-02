# 模块卡 · core/patch_receiver

> 源: `core/patch_receiver.py` · 1886 行 · 卡生成于 mtime 1792079089
> 职责: 筱溪补丁接收接口（V7.15-1 补丁生命周期管理增强版）。

## 入口符号（行号定位用，禁止整读源码）
- class `PatchStatus` L91
- class `PatchType` L107
- class `PatchPriority` L119
- class `PatchImpact` L136
- class `PatchValidationResult` L167
- class `PatchEntry` L200
- class `PatchReceiver` L366
- def `_utc_now_iso` L321
- def `_compute_checksum` L326
- def `_safe_json_dump` L331
- def `_validate_target_path` L342
- def `get_patch_receiver` L1801
- def `reset_patch_receiver` L1823
- def `submit_patch` L1834
- def `get_patch` L1839
- def `get_patch_by_name` L1844
- def `list_patches` L1849
- def `apply_patch` L1854
- def `rollback_patch` L1859
- def `review_patch` L1864
- def `validate_patch_syntax` L1869
- def `check_patch_safety` L1874
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- self_patch_gate

## 它依赖的 core 模块
- capability_registry
- enhanced_event_bus
- log_compat
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_extreme_boundary_stress.py
- tests/test_self_patch_gate_e2e.py
