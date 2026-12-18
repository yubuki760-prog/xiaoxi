# 模块卡 · core/chapter_continuity_candidates

> 源: `core/chapter_continuity_candidates.py` · 218 行 · 卡生成于 mtime 1797511295
> 职责: 从正文提取时间/地点/视角的待复核候选；不猜测未写出的转场或内心。

## 入口符号（行号定位用，禁止整读源码）
- def `_chapters` L36
- def `_finding` L53
- def `detect_time_candidates` L64
- def `_same_time_location` L91
- def `detect_location_candidates` L110
- def `_pov_finding` L126
- def `detect_pov_candidates` L141
- def `_presence_figures` L154
- def `_presence_finding` L160
- def `_presence_gap_findings` L175
- def `detect_presence_candidates` L193
- def `detect_continuity_candidates` L206

## 调用方（谁 import 它）
- continuity_candidate_audit

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_continuity_candidates.py
- tests/test_chapter_continuity_presence.py
