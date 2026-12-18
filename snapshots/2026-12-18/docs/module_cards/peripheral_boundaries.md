# 模块卡 · core/peripheral_boundaries

> 源: `core/peripheral_boundaries.py` · 294 行 · 卡生成于 mtime 1796572860
> 职责: 外围能力域清单与控制器私有访问审计（只读、确定性 AST）。

## 入口符号（行号定位用，禁止整读源码）
- def `domain_for` L144
- def `domain_files` L152
- def `_is_private_name` L162
- def `_is_controller_owner` L166
- def `_is_legacy_controller_ref` L172
- def `_private_access_name` L180
- def `_getattr_private_name` L188
- def `_attribute_private_name` L197
- def `controller_private_references` L201
- def `_edge_exception` L214
- def `_evaluate_domain_edge` L222
- def `evaluate_import_edges` L236
- def `_private_exception_keys` L263
- def `audit_private_accesses` L271

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_peripheral_boundaries_contract.py
