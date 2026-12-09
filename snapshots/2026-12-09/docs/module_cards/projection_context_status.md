# 模块卡 · core/projection_context_status

> 源: `core/projection_context_status.py` · 93 行 · 卡生成于 mtime 1796672199
> 职责: 把章节级派生投影状态附加到进入 prompt 的卡片与伏笔条目。

## 入口符号（行号定位用，禁止整读源码）
- def `_projection_item` L12
- def `chapter_projection` L20
- def `annotate_project_foreshadow_seeds` L40
- def `context_with_foreshadow_projection` L55
- def `annotate_foreshadow_seeds` L62
- def `stale_foreshadow_note` L82

## 调用方（谁 import 它）
- chapter_state_lifecycle_mixin
- context_builder
- narrative_contract
- projection_archive_status

## 它依赖的 core 模块
- chapter_state_store
- projection_archive_status

## 读取的配置键
- （无）

## 相关测试
- tests/test_context_state_bridge.py
- tests/test_projection_prompt_staleness.py
