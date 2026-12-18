# 模块卡 · core/writing_project_paths

> 源: `core/writing_project_paths.py` · 79 行 · 卡生成于 mtime 1797511921
> 职责: 书稿/报告资源路径解析与越界防护（自 writing_project_service 外移，行为不变）。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPathError` L15
- def `is_relative_to` L19
- def `resolve_existing_path` L27
- def `ensure_within_roots` L35
- def `validate_resource_suffix` L41
- def `resolve_resource` L54
- def `resolve_directory` L70

## 调用方（谁 import 它）
- writing_project_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
