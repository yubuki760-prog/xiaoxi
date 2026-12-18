# 模块卡 · core/gui_writing_center

> 源: `core/gui_writing_center.py` · 572 行 · 卡生成于 mtime 1797410243
> 职责: 写作中心独立 Tk 组件：五页、状态条、分页和命令注入。

## 入口符号（行号定位用，禁止整读源码）
- class `WritingCenter` L66
- def `writing_state` L26
- def `_unique_project_iid` L55

## 调用方（谁 import 它）
- gui_writing_center_mount

## 它依赖的 core 模块
- gui_writing_center_actions
- gui_writing_center_polling
- gui_writing_center_resources
- gui_writing_center_tooltips
- gui_writing_generation
- gui_writing_presentation
- gui_writing_project_panel
- writing_command_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_accessibility.py
- tests/test_writing_center_project_actions.py
- tests/test_writing_center_widget.py
- tests/test_writing_polling.py
- tests/test_writing_project_tree_identity.py
