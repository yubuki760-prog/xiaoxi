# 模块卡 · core/writing_generation_permission

> 源: `core/writing_generation_permission.py` · 148 行 · 卡生成于 mtime 1796895490
> 职责: 批量正文生成的统一许可检查；只读取 PSM，不自动确认大纲或放开权限。

## 入口符号（行号定位用，禁止整读源码）
- def `_same_dir` L8
- def `_denied` L17
- def `controller_permission_block` L24
- def `_psm_binding` L33
- def `_psm_binding_block` L41
- def `_permission_reasons` L54
- def `_missing_psm_block` L67
- def `_placeholder_nums_from_path` L73
- def `_outline_placeholder_block` L97
- def `_psm_permission_block` L111
- def `generation_permission_block` L128

## 调用方（谁 import 它）
- ai_controller_helpers
- book_run_adapter
- chapter_authorization_gate

## 它依赖的 core 模块
- outline_chapter_contract

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_generation_permission.py
