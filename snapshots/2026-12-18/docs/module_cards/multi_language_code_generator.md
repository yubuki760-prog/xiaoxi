# 模块卡 · core/multi_language_code_generator

> 源: `core/multi_language_code_generator.py` · 2626 行 · 卡生成于 mtime 1796732600
> 职责: 多语言代码生成器 (V7.10-2 筱溪自进化系统)。

## 入口符号（行号定位用，禁止整读源码）
- class `GenerationResult` L49
- class `AnalysisResult` L91
- class `ValidationResult` L118
- class `CodeGenerationStrategy` L218
- class `PythonCodeGenerator` L320
- class `JavaScriptCodeGenerator` L920
- class `CSSCodeGenerator` L1348
- class `HTMLCodeGenerator` L1553
- class `ShellCodeGenerator` L1732
- class `ConfigFileGenerator` L1921
- class `MultiLanguageCodeGenerator` L2132
- def `detect_language` L187
- def `check_dangerous_patterns` L200
- def `get_multi_language_generator` L2611
- def `reset_generator` L2623
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_dynamic_core_protection_category_rules.py
- tests/test_python_code_generator_analysis.py
