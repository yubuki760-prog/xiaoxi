# 模块卡 · core/quality_density_findings

> 源: `core/quality_density_findings.py` · 85 行 · 卡生成于 mtime 1796795744
> 职责: 章节信息密度的可解释提示；只做定位，不直接生成质量扣分。

## 入口符号（行号定位用，禁止整读源码）
- def `collect_density_advisory` L13
- def `merge_density_advisory` L23
- def `export_density_advisories` L29
- def `_thin_paragraph` L36
- def `_find_thin_paragraphs` L55
- def `density_findings` L70

## 调用方（谁 import 它）
- chapter_continuity_prompt
- quality_inspector

## 它依赖的 core 模块
- density_auditor

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_density_voice_efficacy.py
