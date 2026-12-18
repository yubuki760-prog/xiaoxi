# 模块卡 · core/project_state_validation

> 源: `core/project_state_validation.py` · 109 行 · 卡生成于 mtime 1797507914
> 职责: PSM 核心字段类型校验：脏状态必须显式阻断，不能带着错误类型继续迁移。

## 入口符号（行号定位用，禁止整读源码）
- def `_is_int` L7
- def `_require` L11
- def `migrate_state_extensions` L16
- def `state_validation_error` L30
- def `_validate_int_fields` L41
- def `_validate_bool_fields` L53
- def `_validate_string_fields` L60
- def `_validate_progress_consistency` L72
- def `_validate_list_fields` L84
- def `validate_state_fields` L98

## 调用方（谁 import 它）
- project_state_manager

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
