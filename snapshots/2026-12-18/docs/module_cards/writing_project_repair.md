# 模块卡 · core/writing_project_repair

> 源: `core/writing_project_repair.py` · 98 行 · 卡生成于 mtime 1796964036
> 职责: 失效写作计划的项目路径识别与修复候选；只预览，不自动改绑。

## 入口符号（行号定位用，禁止整读源码）
- class `RepairCandidate` L12
- def `_read_json` L18
- def `_looks_like_project` L28
- def `_state_index_paths` L41
- def `_candidate_paths` L50
- def `_candidate_reason` L61
- def `_resolved_project_directory` L73
- def `repair_candidates` L83

## 调用方（谁 import 它）
- writing_plan_migration
- writing_project_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_plan_migration_workspace.py
