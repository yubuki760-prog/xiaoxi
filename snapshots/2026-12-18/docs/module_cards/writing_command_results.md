# 模块卡 · core/writing_command_results

> 源: `core/writing_command_results.py` · 120 行 · 卡生成于 mtime 1797494797
> 职责: 写作命令的诊断脱敏与导出/终审结果归一；不执行具体写作业务。

## 入口符号（行号定位用，禁止整读源码）
- def `sanitize_text` L21
- def `sanitize_diagnostic` L32
- def `result_payload` L46
- def `failure_result` L51
- def `export_result` L63
- def `_audit_check_items` L83
- def `_audit_incomplete` L91
- def `_audit_verdict` L101
- def `audit_result` L111

## 调用方（谁 import 它）
- writing_command_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_command_audit_result_summary.py
