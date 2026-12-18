# 模块卡 · core/chapter_artifact_recovery

> 源: `core/chapter_artifact_recovery.py` · 133 行 · 卡生成于 mtime 1797443065
> 职责: 六件套恢复完整性判定：只有属于当前 accepted 版本的工件才可跳过。

## 入口符号（行号定位用，禁止整读源码）
- def `artifact_is_current` L10
- def `accepted_body_write_block_reason` L34
- def `summary_is_usable` L72
- def `recovery_required_paths` L84
- def `_recovery_item_pending` L97
- def `recovery_files_to_write` L114

## 调用方（谁 import 它）
- accepted_artifact_recovery
- chapter_persistence_service
- chapter_summary_receipt_writer
- summary_projection_recovery

## 它依赖的 core 模块
- chapter_lifecycle
- fallback_trace

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_lifecycle.py
