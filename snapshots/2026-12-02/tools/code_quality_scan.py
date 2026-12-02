"""筱溪代码质量扫描器（统一检测入口）。

一条命令跑齐 32 个检测工具，按 6 个分组组织，产出机器可读 JSON + 人读 Markdown 报告。

分组（--groups 可选）：
    静态质量   static        ruff（静态检查）、vulture（死代码）、radon（圈复杂度）、
                             xenon（复杂度门禁）、complexipy（认知复杂度）、tryceratops（异常处理）、
                             refurb（API 现代化）、deadcode（AST 死代码）、pylint（高信号综合）、
                             vermin（最低 Python 版本探测）、lizard（圈复杂度/函数长度/参数个数）、
                             pygount（代码/注释/空行统计）
    安全       security      bandit（安全扫描）、pip-audit（依赖漏洞）、semgrep（语义安全规则）、
                             detect-secrets（密钥/令牌扫描）、dlint（危险坏味道规则）
    类型检查   type          mypy、pyright、basedpyright（严格档）
    文档拼写   docs          codespell（拼写）、interrogate（docstring 覆盖率）、pydocstyle（文档规范）、
                             darglint2（文档一致性）、pymarkdown（Markdown 规范）
    依赖卫生   deps          deptry（未声明/未使用/传递依赖）、pipdeptree（依赖冲突）、
                             pip-licenses（许可证审计）
    架构       architecture  import-linter（分层契约）、pycycle（循环导入）、
                             pydeps（模块依赖图 + 环检测）、importtime（模块导入耗时排行）

用法：
    python tools/code_quality_scan.py                       # 跑全部分组，出报告
    python tools/code_quality_scan.py --groups static       # 只跑静态质量组
    python tools/code_quality_scan.py --groups type docs    # 跑类型 + 文档组
    python tools/code_quality_scan.py --list-groups         # 列出分组与工具
    python tools/code_quality_scan.py --update-baseline     # 重置棘轮零点（默认仅 gate 工具）
    python tools/code_quality_scan.py --baseline-check      # 只拦"新增问题"（回归总闸调用）
    python tools/code_quality_scan.py --with-coverage       # 附加 pytest 覆盖率（较慢/发热）
    python tools/code_quality_scan.py --targets core        # 只扫指定目标

输出（默认在 code_fix_report/）：
    code_quality_report.json    机器可读全量报告（供 AI 修复直接消费）
    code_quality_report.md      人读摘要（按分组/工具分区、按规则码聚合、列最差项）
    tools/<tool>.json           单工具阶段产物（每个工具执行后立即落盘，供 AI 逐项定位修复）
    code_quality_baseline.json  基线棘轮零点（--update-baseline / 首次 --baseline-check 生成）

设计原则（对齐《工作规则》第 7/10 条，禁打地鼠、禁静默兜底）：
- 报告优先：存量债务大，默认只检测不阻断——硬阈值会让总闸永久变红、红灯失去信号价值。
- 基线棘轮：--baseline-check 只对"新增"问题亮红。修复存量不会被拦，新增退化必红。
- 单步容错：任一工具执行异常/超时 → 该工具标记「跳过」并把原因写入其阶段产物，
  绝不中断整体扫描；只有"闸门工具缺失"才判环境失败（exit 2），保证总闸安全。
- 闸门瘦身：回归总闸只跑 [scan].gate_tools（默认 ruff/vulture/radon/bandit，快且高信号）；
  类型检查（mypy/pyright/basedpyright）、复杂度门禁（xenon/complexipy）、语义安全（semgrep）、
  pylint/darglint2 等重型工具不入闸，避免拖慢总闸、增大发热；需要时把工具名加进 gate_tools 即可纳入棘轮。
- 离线可用（全部工具均可离线运行）：
    semgrep 用本地规则集（tools/semgrep_rules/local.yaml）；
    pip-audit / semgrep 带 offline_tolerant，联网环节失败时标记「跳过」而非判红；
    detect-secrets 用 --all-files，不依赖 git；pymarkdown/pip-licenses/import-linter/basedpyright 纯本地。
- 工具缺失不静默：报告显式标注「不可用/跳过」；仅闸门工具缺失才 exit 2（非闸门工具缺失不阻断）。
- 配置唯一事实源：项目根 code_quality.toml。
- 退出码：0=正常（含"非闸门工具被跳过/不可用"）；1=基线棘轮发现新增问题；2=环境失败（闸门工具缺失/参数错误）。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - 兼容旧解释器
    tomllib = None  # type: ignore[assignment]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "code_quality.toml"

# ---------------------------------------------------------------------------
# 分组与工具元数据（唯一事实源，报告/脚本/校验均以此为准）
# ---------------------------------------------------------------------------
GROUP_ORDER: list[str] = ["static", "security", "type", "docs", "deps", "architecture"]
GROUP_TITLES: dict[str, str] = {
    "static": "静态质量",
    "security": "安全",
    "type": "类型检查",
    "docs": "文档拼写",
    "deps": "依赖卫生",
    "architecture": "架构",
}
# 工具顺序（与 GROUP_ORDER 一致；同组内按此顺序）
TOOL_ORDER: list[str] = [
    "ruff", "vulture", "radon", "xenon", "complexipy", "tryceratops",
    "refurb", "deadcode", "pylint", "vermin", "lizard", "pygount",
    "eradicate", "cohesion", "wemake",
    "bandit", "pip-audit", "semgrep", "detect-secrets", "dlint",
    "mypy", "pyright", "basedpyright", "ty", "pyrefly",
    "codespell", "interrogate", "pydocstyle", "darglint2", "pymarkdown", "pydoclint",
    "docformatter", "rstcheck",
    "deptry", "pipdeptree", "pip-licenses", "validate-pyproject", "check-jsonschema",
    "yamllint",
    "import-linter", "pycycle", "pydeps", "importtime",
]
TOOL_GROUP: dict[str, str] = {
    "ruff": "static", "vulture": "static", "radon": "static",
    "xenon": "static", "complexipy": "static", "tryceratops": "static",
    "refurb": "static", "deadcode": "static", "pylint": "static",
    "vermin": "static", "lizard": "static", "pygount": "static",
    "eradicate": "static", "cohesion": "static", "wemake": "static",
    "bandit": "security", "pip-audit": "security", "semgrep": "security",
    "detect-secrets": "security", "dlint": "security",
    "mypy": "type", "pyright": "type", "basedpyright": "type",
    "ty": "type", "pyrefly": "type",
    "codespell": "docs", "interrogate": "docs", "pydocstyle": "docs",
    "darglint2": "docs", "pymarkdown": "docs", "pydoclint": "docs",
    "docformatter": "docs", "rstcheck": "docs",
    "deptry": "deps", "pipdeptree": "deps", "pip-licenses": "deps",
    "validate-pyproject": "deps", "check-jsonschema": "deps", "yamllint": "deps",
    "import-linter": "architecture", "pycycle": "architecture",
    "pydeps": "architecture", "importtime": "architecture",
}
TOOL_TITLES: dict[str, str] = {
    "ruff": "ruff 静态检查", "vulture": "vulture 死代码", "radon": "radon 圈复杂度",
    "xenon": "xenon 复杂度门禁", "complexipy": "complexipy 认知复杂度",
    "tryceratops": "tryceratops 异常处理",
    "refurb": "refurb API 现代化", "deadcode": "deadcode AST 死代码",
    "pylint": "pylint 高信号综合",
    "vermin": "vermin 最低 Python 版本", "lizard": "lizard 复杂度/函数长度/参数",
    "pygount": "pygount 代码/注释行统计",
    "eradicate": "eradicate 注释代码检测",
    "cohesion": "cohesion 类内聚度（LCOM）",
    "wemake": "wemake 严格风格规则（WPS）",
    "bandit": "bandit 安全扫描", "pip-audit": "pip-audit 依赖漏洞",
    "semgrep": "semgrep 语义安全规则", "detect-secrets": "detect-secrets 密钥扫描",
    "dlint": "dlint 危险坏味道规则",
    "mypy": "mypy 类型检查", "pyright": "pyright 类型检查",
    "basedpyright": "basedpyright 严格类型",
    "ty": "ty 类型检查（含未注解函数体）",
    "pyrefly": "pyrefly 类型检查（Pydantic/Django 感知）",
    "codespell": "codespell 拼写检查", "interrogate": "interrogate 文档覆盖率",
    "pydocstyle": "pydocstyle 文档规范",
    "darglint2": "darglint2 文档一致性", "pymarkdown": "pymarkdown Markdown 规范",
    "pydoclint": "pydoclint 文档与签名一致性",
    "docformatter": "docformatter 文档字符串格式（PEP 257）",
    "rstcheck": "rstcheck reStructuredText 语法校验",
    "deptry": "deptry 依赖卫生", "pipdeptree": "pipdeptree 依赖冲突",
    "pip-licenses": "pip-licenses 许可证审计",
    "validate-pyproject": "validate-pyproject 打包配置校验",
    "check-jsonschema": "check-jsonschema JSON/YAML 配置校验",
    "yamllint": "yamllint YAML 规范检查",
    "import-linter": "import-linter 架构契约",
    "pycycle": "pycycle 循环导入", "pydeps": "pydeps 模块依赖图/环检测",
    "importtime": "importtime 导入耗时排行",
}
# 工具名 → 配置段名（带连字符的工具在 TOML 里用下划线，键更友好）
TOOL_CONFIG_KEY: dict[str, str] = {
    "pip-audit": "pip_audit",
    "detect-secrets": "detect_secrets",
    "pip-licenses": "pip_licenses",
    "import-linter": "import_linter",
    "validate-pyproject": "validate_pyproject",
    "check-jsonschema": "check_jsonschema",
}
# 需要以「独立可执行文件」调用（而非 python -m）的工具。
# 这些工具要么是包无 __main__（complexipy），要么官方弃用 python -m（semgrep），
# 要么 -m 入口不稳定；统一从运行时 Scripts 目录定位其 .exe。
TOOL_SCRIPT_EXE: dict[str, str] = {
    "complexipy": "complexipy.exe",
    "semgrep": "semgrep.exe",
    "refurb": "refurb.exe",
    "deadcode": "deadcode.exe",
    "detect-secrets": "detect-secrets.exe",
    "basedpyright": "basedpyright.exe",
    "darglint2": "darglint2.exe",
    "pymarkdown": "pymarkdown.exe",
    "pip-licenses": "pip-licenses.exe",
    # import-linter 的 CLI 命令名是 lint-imports（包名才是 import-linter）
    "import-linter": "lint-imports.exe",
    # 第三批：无稳定 -m 入口的包，统一走 Scripts 下的 .exe
    "vermin": "vermin.exe",
    "lizard": "lizard.exe",
    "pygount": "pygount.exe",
    "pycycle": "pycycle.exe",
    "pydeps": "pydeps.exe",
    # dlint 是 flake8 插件，CLI 即 flake8
    "dlint": "flake8.exe",
    # 第四批：无稳定 -m 入口的包，统一走 Scripts 下的 .exe
    "cohesion": "cohesion.exe",
    "pydoclint": "pydoclint.exe",
    # 第五批：Rust 实现 / 独立 CLI，无 python -m 入口，统一走 Scripts 下的 .exe
    "ty": "ty.exe",
    "pyrefly": "pyrefly.exe",
    "validate-pyproject": "validate-pyproject.exe",
    "check-jsonschema": "check-jsonschema.exe",
    # 第六批：wemake 是 flake8 插件（CLI 即 flake8）；yamllint 有独立 CLI
    "wemake": "flake8.exe",
    "yamllint": "yamllint.exe",
    # 第七批：纯离线独立 CLI（无稳定 python -m 入口）
    "docformatter": "docformatter.exe",
    "rstcheck": "rstcheck.exe",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "scan": {
        "targets": ["core", "launcher", "plugins", "tools", "packaging",
                    "macros", "migrations", "main.py"],
        "report_dir": "code_fix_report",
        "max_items": 4000,
        "gate_tools": ["ruff", "vulture", "radon", "bandit"],
    },
    "ruff": {"select": ["F", "E9", "E7", "B",
                        "T20", "T10", "TD", "FIX", "LOG", "DTZ", "PERF",
                        "ASYNC", "ARG", "N", "RUF", "RET", "SIM", "C4", "PIE",
                        "RSE", "EM", "PTH", "FBT", "ISC", "TID", "EXE", "A", "PGH",
                        # 第七批：补「导入排序(I)」「语法现代化(UP)」「日志格式(G)」
                        # 「盲捕获(BLE)」「pytest 风格(PT)」五个高信号规则族
                        "I", "UP", "G", "BLE", "PT"],
             "ignore": ["E501", "RUF001", "RUF002", "RUF003"], "line_length": 120,
             # advisory：仍纳入扫描并在报告中「完整可见」，但**不计入棘轮/闸门**的规则族。
             # 用于「与项目既定架构/风格约定冲突、但非缺陷」的族（如盲捕获、pathlib 迁移、
             # 遗留 print、未使用参数、布尔位置参数、朴素本地时间）——避免用「删规则」掩盖，
             # 也避免把约定偏差当成回归去污染闸门。
             "advisory": []},
    "vulture": {"min_confidence": 80, "whitelist": ".vulture_whitelist.py",
                "targets": ["core", "launcher", "plugins", "tools", "packaging",
                            "macros", "migrations", "main.py"]},
    "radon": {"report_min_rank": "C", "worst_limit": 60, "mi_worst_limit": 20},
    "bandit": {"skips": ["B101", "B110", "B112", "B311", "B404"],
               "exclude_dirs": ["tests", ".venv", ".runtime", "backup_files",
                                "novel_projects", "knowledge_base", "logs"]},
    "mypy": {"enabled": True, "timeout": 900,
             "extra_args": ["--ignore-missing-imports", "--no-error-summary",
                            "--show-error-codes", "--follow-imports=silent"]},
    "pyright": {"enabled": True, "timeout": 900},
    "codespell": {"enabled": True, "timeout": 300,
                  "skip": ["*.json", "*.log", "*.csv", "*.tsv", "*.png", "*.jpg",
                           "*.jpeg", "*.gif", "*.ico", "*.svg", "*.lock", "*.min.js",
                           "*.min.css", "*.pyc"],
                  "ignore_words_list": []},
    "interrogate": {"enabled": True, "timeout": 300, "fail_under": 0},
    "deptry": {"enabled": True, "timeout": 600},
    "pip_audit": {"enabled": True, "timeout": 600, "requirements": "requirements.txt",
                  "offline_tolerant": True},
    "xenon": {"enabled": True, "timeout": 300,
              "max_absolute": "D", "max_modules": "C", "max_average": "C"},
    "complexipy": {"enabled": True, "timeout": 300, "max_complexity_allowed": 15},
    "tryceratops": {"enabled": True, "timeout": 300,
                    "exclude": ["tests", ".venv", ".runtime", "backup_files",
                                "novel_projects", "knowledge_base", "logs", "旧版本"]},
    "pydocstyle": {"enabled": True, "timeout": 300,
                   "select": ["D201", "D202", "D205", "D209", "D210", "D301", "D402"]},
    "pipdeptree": {"enabled": True, "timeout": 300},
    "semgrep": {"enabled": True, "timeout": 900,
                "config": "tools/semgrep_rules/local.yaml",
                "exclude_dirs": ["tests", ".venv", ".runtime", "backup_files",
                                 "novel_projects", "knowledge_base", "logs", "旧版本"],
                "offline_tolerant": True},
    # ---- 第二批新增工具（静态质量补充）----
    "refurb": {"enabled": True, "timeout": 600},
    "deadcode": {"enabled": True, "timeout": 600},
    "pylint": {"enabled": True, "timeout": 1800,
               "enable": ["E", "R0801", "R0901", "R0902", "R0904", "R0911",
                          "R0912", "R0913", "R0914", "R0915", "R0916", "R0917"],
               "extra_disable": ["E0401", "E1101", "E0611"],
               "min_similarity_lines": 8, "max_line_length": 120},
    # ---- 第二批新增工具（安全补充）----
    "detect_secrets": {"enabled": True, "timeout": 600,
                       "exclude_files": r"backup_files|\.runtime|\.venv|novel_projects|"
                                        r"knowledge_base|learning_resources|logs|旧版本"},
    # ---- 第二批新增工具（类型检查补充）----
    "basedpyright": {"enabled": True, "timeout": 900},
    # ---- 第五批新增工具（类型检查补充）----
    # ty：Astral 极速类型检查器，与 mypy/pyright 互补——会检查「无注解函数体」（mypy 默认跳过）。
    "ty": {"enabled": True, "timeout": 900},
    # pyrefly：Facebook 类型检查器，内置 Pydantic/Django 支持，独立推理引擎交叉验证。
    "pyrefly": {"enabled": True, "timeout": 900},
    # ---- 第二批新增工具（文档拼写补充）----
    "darglint2": {"enabled": True, "timeout": 1200},
    "pymarkdown": {"enabled": True, "timeout": 600, "targets": [".", "docs"],
                   "disable_rules": ["MD013", "MD024", "MD026", "MD036", "MD033"]},
    # ---- 第二批新增工具（依赖卫生补充）----
    "pip_licenses": {"enabled": True, "timeout": 300,
                     "deny_patterns": [r"\bAGPL", r"\bGPL", r"\bSSPL"]},
    # ---- 第五批新增工具（打包/配置卫生）----
    # validate-pyproject：按 PEP 621/518 规范校验 pyproject.toml（纯离线）。
    "validate_pyproject": {"enabled": True, "timeout": 300,
                           "files": ["pyproject.toml"]},
    # check-jsonschema：校验项目内 JSON/YAML 配置（语法 + 有则用 schema；纯离线）。
    # schemas_dir 下按 `<文件名>.schema.json` 放置 JSON Schema 即自动生效；
    # 未提供 schema 时用内置「宽松 schema」仅做语法/可解析性校验（防配置文件损坏）。
    "check_jsonschema": {"enabled": True, "timeout": 300,
                         "schemas_dir": "tools/schemas",
                         "fallback_schema": "tools/schemas/_permissive.schema.json",
                         "extensions": [".json", ".yaml", ".yml"],
                         "exclude": [".runtime", ".venv", "backup_files",
                                     "novel_projects", "knowledge_base", "logs",
                                     "旧版本", "code_fix_report", "__pycache__",
                                     "node_modules", "data"]},
    # ---- 第二批新增工具（架构）----
    "import_linter": {"enabled": True, "timeout": 300, "no_logo": True, "no_cache": True},
    # ---- 第三批新增工具（静态质量补充）----
    "vermin": {"enabled": True, "timeout": 600, "target": "3.11",
               "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                           "knowledge_base", "logs", "旧版本", "code_fix_report"]},
    "lizard": {"enabled": True, "timeout": 600, "languages": ["python"],
               "ccn": 15, "length": 200, "arguments": 10, "worst_limit": 40},
    "pygount": {"enabled": True, "timeout": 600,
                "min_code_lines": 50,
                "exclude_dirs": [".runtime", ".venv", "backup_files", "novel_projects",
                                 "knowledge_base", "logs", "旧版本", "code_fix_report",
                                 "__pycache__"]},
    # ---- 第三批新增工具（安全补充）----
    "dlint": {"enabled": True, "timeout": 600, "select": ["DUO"],
              "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                          "knowledge_base", "logs", "旧版本", "code_fix_report"]},
    # ---- 第三批新增工具（架构补充）----
    "pycycle": {"enabled": True, "timeout": 600,
                "ignore": [".runtime", ".venv", "backup_files", "novel_projects",
                           "knowledge_base", "logs", "旧版本", "code_fix_report", ".git"]},
    "pydeps": {"enabled": True, "timeout": 900,
               "targets": ["core", "plugins"],
               "exclude_dirs": [".runtime", ".venv", "backup_files", "novel_projects",
                                "knowledge_base", "logs", "旧版本", "code_fix_report"]},
    "importtime": {"enabled": True, "timeout": 900,
                   "targets": ["core", "plugins"],
                   "top_n": 40, "min_self_ms": 20.0},
    # ---- 第四批新增工具（静态质量补充）----
    "eradicate": {"enabled": True, "timeout": 600, "aggressive": True,
                  "max_per_file": 50,
                  "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                              "knowledge_base", "logs", "旧版本", "code_fix_report",
                              "__pycache__"]},
    "cohesion": {"enabled": True, "timeout": 600, "threshold": 60,
                 "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                             "knowledge_base", "logs", "旧版本", "code_fix_report"]},
    # ---- 第四批新增工具（文档拼写补充）----
    "pydoclint": {"enabled": True, "timeout": 1200, "style": "google",
                  "arg_type_hints_in_signature": False,
                  "arg_type_hints_in_docstring": False,
                  "skip_checking_short_docstrings": False,
                  "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                              "knowledge_base", "logs", "旧版本", "code_fix_report"]},
    # ---- 第六批新增工具（静态质量补充）----
    # wemake-python-styleguide：flake8 插件族（WPS 规则），强约束「一致性/复杂度/命名/
    # 重构提示」，与 ruff/pylint/refurb 互补。用 --isolated 忽略外部配置，仅取 WPS 码。
    "wemake": {"enabled": True, "timeout": 1800, "max_line_length": 120,
               "max_per_file": 200,
               "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                           "knowledge_base", "logs", "旧版本", "code_fix_report",
                           "__pycache__"]},
    # ---- 第六批新增工具（依赖/配置卫生补充）----
    # yamllint：YAML 配置文件规范检查（缩进/行宽/文档起始等），补 check-jsonschema
    # 只校验「结构合法性」之外的「书写规范」维度。纯离线。
    "yamllint": {"enabled": True, "timeout": 300, "max_line_length": 120,
                 "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                             "knowledge_base", "logs", "旧版本", "code_fix_report",
                             "__pycache__", "node_modules"]},
    # ---- 第七批新增工具（文档拼写补充）----
    # docformatter：按 PEP 257 规范化文档字符串（摘要行句号/首行空行/换行宽度）。
    # 与 pydocstyle（检查「是否合规」）、pydoclint（检查「与签名是否一致」）互补——
    # 本工具回答「格式该怎么改」，直接给可套用的 diff。纯离线。
    "docformatter": {"enabled": True, "timeout": 600,
                     "wrap_summaries": 120, "wrap_descriptions": 120,
                     "max_per_file": 50,
                     "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                                 "knowledge_base", "logs", "旧版本", "code_fix_report",
                                 "__pycache__"]},
    # rstcheck：reStructuredText 语法/引用校验，补 pymarkdown（Markdown）之外的 RST 维度。
    # 纯离线（docutils + rstcheck-core）。
    "rstcheck": {"enabled": True, "timeout": 600, "report_level": "WARNING",
                 "extensions": [".rst"],
                 # RST 常落在 docs/，故在扫描目标之外显式纳入 docs
                 "targets": ["docs", "core", "launcher", "plugins", "tools",
                             "packaging", "macros", "migrations"],
                 "exclude": [".runtime", ".venv", "backup_files", "novel_projects",
                             "knowledge_base", "logs", "旧版本", "code_fix_report",
                             "__pycache__", "node_modules", "build", "dist"]},
    "coverage": {"enabled": False, "source": ["core"], "fail_under": 0},
}

_RANK_ORDER = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6}


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists() or tomllib is None:
        return DEFAULT_CONFIG
    with CONFIG_PATH.open("rb") as fh:
        data = tomllib.load(fh)
    return _deep_merge(DEFAULT_CONFIG, data)


def _tool_cfg(cfg: dict[str, Any], tool: str) -> dict[str, Any]:
    return cfg.get(TOOL_CONFIG_KEY.get(tool, tool), {}) or {}


# ---------------------------------------------------------------------------
# 环境
# ---------------------------------------------------------------------------
def _python_exe() -> str:
    for cand in (PROJECT_ROOT / ".venv" / "Scripts" / "python.exe",
                 PROJECT_ROOT / ".runtime" / "python311_full" / "python.exe"):
        if cand.exists():
            return str(cand)
    return sys.executable


def _ruff_exe() -> str | None:
    for cand in (PROJECT_ROOT / ".venv" / "Scripts" / "ruff.exe",
                 PROJECT_ROOT / ".runtime" / "python311_full" / "Scripts" / "ruff.exe"):
        if cand.exists():
            return str(cand)
    return shutil.which("ruff")


def _script_exe(tool: str) -> str | None:
    """定位以「独立可执行文件」方式调用的工具。

    这些工具无法稳定地用 `python -m` 调用（complexipy 是包无 __main__；semgrep 官方
    已弃用 `python -m semgrep`；refurb/deadcode/darglint2/pymarkdown/pip-licenses/
    basedpyright/detect-secrets 的 -m 入口不稳定），统一走运行时 Scripts 下的 .exe。
    """
    exe_name = TOOL_SCRIPT_EXE.get(tool)
    if not exe_name:
        return None
    for scripts in (PROJECT_ROOT / ".venv" / "Scripts",
                    PROJECT_ROOT / ".runtime" / "python311_full" / "Scripts"):
        cand = scripts / exe_name
        if cand.exists():
            return str(cand)
    return shutil.which(exe_name)


def _run(cmd: list[str], timeout: int = 900,
         env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = None
    if env_extra:
        env = dict(os.environ)
        env.update(env_extra)
    return subprocess.run(cmd, cwd=str(PROJECT_ROOT), text=True, encoding="utf-8",  # nosec B603 —— 扫描器执行工具列表参数，无 shell
                          errors="replace", capture_output=True, timeout=timeout, env=env)


def _rel(path: str) -> str:
    if not path:
        return ""
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except Exception:
        return str(path).replace("\\", "/")


def _looks_unavailable(proc: subprocess.CompletedProcess) -> str | None:
    """识别"工具未安装"这类环境失败（区别于"有发现问题所以非0退出"）。"""
    blob = ((proc.stdout or "") + "\n" + (proc.stderr or "")).lower()
    for marker in ("no module named", "is not recognized", "command not found",
                   "cannot find the file", "系统找不到"):
        if marker in blob:
            return (proc.stderr or proc.stdout or "").strip()[-400:]
    return None


def _first_json(text: str, default: str) -> str:
    """从可能夹带前导日志 / 多段输出的文本中截取**首个完整 JSON 值**。

    兼容 `{...}` 对象与 `[...]` 数组：取两者中更靠前的分隔符作起点，再用
    `raw_decode` 只保留首个完整 JSON 值、丢弃其后的多余内容。

    历史坑：旧实现按 `{`→`[` 顺序查找，且在 `{` 恰好位于 idx==0（如对象输出经
    `.strip()` 去掉前导换行后）时不 break，于是继续命中内层第一个 `[` 并从这里
    误截断——detect-secrets / basedpyright / pip-licenses 三个工具因此全部解析失败。
    """
    raw = (text or "").lstrip("\ufeff \t\r\n").strip()
    starts = [p for p in (raw.find("{"), raw.find("[")) if p >= 0]
    if not starts:
        return raw or default
    raw = raw[min(starts):]
    try:
        _, end = json.JSONDecoder().raw_decode(raw)
        return raw[:end]
    except ValueError:
        return raw


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    """剥离 ANSI 颜色转义。

    部分工具（如 deadcode）即使输出被重定向到管道仍会带色，转义码会插在规则码之前
    （`\\x1b[91mDC01\\x1b[0m`），直接破坏行解析——必须先行剥离再匹配。
    """
    return _ANSI_RE.sub("", text or "")


def _finalize(tool: str, records: list[dict[str, Any]], by_code: Counter,
              counts: Counter, max_items: int, **extra: Any) -> dict[str, Any]:
    records.sort(key=lambda x: (x.get("file", ""), x.get("line") or 0))
    out: dict[str, Any] = {
        "tool": tool, "available": True, "total": len(records),
        "by_code": dict(by_code.most_common()),
        "items": records[:max_items],
        "ratchet_counts": dict(counts),
    }
    out.update(extra)
    return out


def _skip_result(tool: str, note: str) -> dict[str, Any]:
    """构造「跳过」结果。

    关键：available 保持 True（不触发环境失败 exit 2）、skipped=True（报告标注「跳过」），
    从而满足「单步出错只跳过并标注、绝不中断整体扫描」。
    """
    return {"tool": tool, "available": True, "skipped": True, "note": note,
            "total": 0, "by_code": {}, "items": [], "ratchet_counts": {}}


def _dump_tool_artifact(tools_dir: Path, tool: str, result: dict[str, Any]) -> None:
    """把单个工具的阶段产物立即落盘，供 AI 按 `文件:行` 逐项定位修复。"""
    try:
        payload = {"tool": tool,
                   "generated_at": datetime.now().isoformat(timespec="seconds"),
                   "result": result}
        (tools_dir / f"{tool}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:  # 产物写入失败不影响扫描主流程，但必须显式提示（禁静默兜底）
        print(f"[警告] 工具产物写入失败（{tool}）：{exc}")


# ---------------------------------------------------------------------------
# 各工具执行器：统一返回 dict，且携带 ratchet_counts（{key: count}）
# ---------------------------------------------------------------------------
def _ruff_is_advisory(code: str, advisory: list[str]) -> bool:
    """判断规则码是否属于「约定偏差族」（advisory：报告可见、不计棘轮）。

    支持两种写法：完整码（如 "BLE001"）或族前缀（如 "PTH" 命中 PTH118/PTH123…）。
    """
    return any(code == a or code.startswith(a) for a in advisory)


def run_ruff(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    exe = _ruff_exe()
    if not exe:
        return {"tool": "ruff", "available": False, "error": "ruff 可执行文件未找到（.venv/.runtime/PATH 均无）"}
    r = cfg["ruff"]
    cmd = [exe, "check", "--output-format=json",
           "--select", ",".join(r["select"]),
           "--ignore", ",".join(r["ignore"]),
           "--line-length", str(r["line_length"]),
           *targets]
    proc = _run(cmd)
    try:
        items = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "ruff", "available": False,
                "error": bad or f"JSON 解析失败：{exc}",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    advisory = [str(a) for a in r.get("advisory", [])]
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    adv_by_code: Counter = Counter()
    adv_records: list[dict[str, Any]] = []
    for it in items:
        code = it.get("code") or "?"
        fpath = _rel(it.get("filename", ""))
        rec = {"file": fpath, "line": (it.get("location") or {}).get("row"),
               "code": code, "message": it.get("message", "")}
        if _ruff_is_advisory(code, advisory):
            adv_by_code[code] += 1
            adv_records.append(rec)
            continue
        by_code[code] += 1
        counts[f"ruff|{fpath}|{code}"] += 1
        records.append(rec)
    return _finalize("ruff", records, by_code, counts, cfg["scan"]["max_items"],
                     advisory_total=len(adv_records),
                     advisory_by_code=dict(adv_by_code.most_common()),
                     advisory_items=adv_records[:cfg["scan"]["max_items"]])


_VULTURE_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+): (?P<msg>.*?) \((?P<conf>\d+)% confidence\)\s*$")
_VULTURE_CODE_RE = re.compile(
    r"^(unused import|unused variable|unused class|unused function|unused method|"
    r"unused property|unused attribute|unreachable code)")


def _vulture_code(msg: str) -> str:
    m = _VULTURE_CODE_RE.match(msg)
    return m.group(1) if m else (msg.split("'")[0].strip()[:40] or "other")


def run_vulture(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    v = cfg["vulture"]
    # vulture 2.x 无 --whitelist 选项：白名单文件须作为「路径」传入，vulture 会把其中
    # 出现的裸名称视为"已使用"。
    # 关键：argparse 的 PATH 是 nargs='*'，所有位置参数必须连续且置于选项之前——
    # 若在 --min-confidence 之后再追加路径，vulture 会报 `unrecognized arguments`（曾致输出恒为 0）。
    paths = list(targets)
    whitelist = PROJECT_ROOT / v["whitelist"]
    if whitelist.exists():
        paths.append(str(whitelist))
    cmd = [py, "-m", "vulture", *paths, "--min-confidence", str(v["min_confidence"])]
    proc = _run(cmd)
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _VULTURE_RE.match(raw.strip())
        if not m:
            continue
        code = _vulture_code(m.group("msg"))
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"vulture|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg"), "confidence": int(m.group("conf"))})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "vulture", "available": False, "error": bad}
    return _finalize("vulture", records, by_code, counts, cfg["scan"]["max_items"])


def run_radon(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    r = cfg["radon"]
    threshold = r["report_min_rank"]
    th = _RANK_ORDER.get(threshold, 3)

    proc = _run([py, "-m", "radon", "cc", "-j", *targets])
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "radon", "available": False,
                "error": bad or f"radon cc JSON 解析失败：{exc}"}

    by_rank, counts, blocks, parse_errors = _radon_collect_blocks(data, th, threshold)

    total, avg, high = _radon_avg_and_high(blocks, th)

    # 可维护性指数（MI）：越低越难维护
    mi_worst = _radon_mi_worst(py, targets, r["mi_worst_limit"])

    return {"tool": "radon", "available": True, "total": total, "average_complexity": avg,
            "by_rank": dict(by_rank.most_common()), "report_min_rank": threshold,
            "high_complexity_count": len(high),
            "worst": high[: r["worst_limit"]], "mi_worst": mi_worst,
            "parse_errors": parse_errors,
            "ratchet_counts": dict(counts)}


def _radon_avg_and_high(blocks: list[dict[str, Any]], th: int,
                        ) -> tuple[int, float, list[dict[str, Any]]]:
    total = len(blocks)
    avg = round(sum((b["complexity"] or 0) for b in blocks) / total, 2) if total else 0.0
    high = [b for b in blocks if _RANK_ORDER.get(b["rank"], 0) >= th]
    high.sort(key=lambda b: (-(b["complexity"] or 0), b["file"], b["line"] or 0))
    return total, avg, high


def _radon_collect_blocks(data: dict[str, Any], th: int, threshold: str,
                          ) -> tuple[Counter, Counter, list[dict[str, Any]], list[dict[str, Any]]]:
    by_rank: Counter = Counter()
    counts: Counter = Counter()
    blocks: list[dict[str, Any]] = []
    parse_errors: list[dict[str, Any]] = []
    for fname, entries in data.items():
        # radon 对无法解析的文件返回 {"error": "..."}（dict）而非块列表，需防御
        if not isinstance(entries, list):
            parse_errors.append({"file": _rel(fname), "error": str(entries)})
            continue
        for e in entries:
            if not isinstance(e, dict):
                continue
            rank = e.get("rank", "?")
            by_rank[rank] += 1
            fpath = _rel(fname)
            blocks.append({"file": fpath, "name": e.get("name"), "type": e.get("type"),
                           "line": e.get("lineno"), "complexity": e.get("complexity"), "rank": rank})
            if _RANK_ORDER.get(rank, 0) >= th:
                counts[f"radon|{fpath}|cc>={threshold}"] += 1
    return by_rank, counts, blocks, parse_errors


def _radon_mi_worst(py: str, targets: list[str], limit: int) -> list[dict[str, Any]]:
    proc_mi = _run([py, "-m", "radon", "mi", "-j", *targets])
    try:
        mi_data = json.loads(proc_mi.stdout or "{}")
        mi_worst = [{"file": _rel(f), "mi": round(v.get("mi", 0.0), 2), "rank": v.get("rank")}
                    for f, v in mi_data.items() if isinstance(v, dict)]
        mi_worst.sort(key=lambda x: x["mi"])
        return mi_worst[:limit]
    except json.JSONDecodeError:
        return []


def run_bandit(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    b = cfg["bandit"]
    cmd = [py, "-m", "bandit", "-r", *targets, "-f", "json", "-q"]
    if b.get("skips"):
        cmd += ["--skip", ",".join(b["skips"])]
    if b.get("exclude_dirs"):
        cmd += ["--exclude", ",".join(b["exclude_dirs"])]
    proc = _run(cmd)
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "bandit", "available": False,
                "error": bad or f"bandit JSON 解析失败：{exc}",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    by_id: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for res in data.get("results", []):
        tid = res.get("test_id", "?")
        fpath = _rel(res.get("filename", ""))
        by_id[tid] += 1
        counts[f"bandit|{fpath}|{tid}"] += 1
        records.append({"file": fpath, "line": res.get("line_number"), "code": tid,
                        "severity": res.get("issue_severity"), "confidence": res.get("issue_confidence"),
                        "message": (res.get("issue_text") or "").strip()})
    return _finalize("bandit", records, by_id, counts, cfg["scan"]["max_items"])


def run_mypy(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    m = _tool_cfg(cfg, "mypy")
    cmd = [py, "-m", "mypy", "--output=json", *m.get("extra_args", []), *targets]
    proc = _run(cmd, timeout=int(m.get("timeout", 900)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        line = raw.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        code = obj.get("code") or "mypy"
        fpath = _rel(obj.get("file", ""))
        by_code[code] += 1
        counts[f"mypy|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": obj.get("line"), "code": code,
                        "severity": obj.get("severity"),
                        "message": obj.get("message", "")})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "mypy", "available": False, "error": bad}
    return _finalize("mypy", records, by_code, counts, cfg["scan"]["max_items"])


def run_pyright(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    p = _tool_cfg(cfg, "pyright")
    cmd = [py, "-m", "pyright", "--outputjson", *targets]
    proc = _run(cmd, timeout=int(p.get("timeout", 900)))
    raw = (proc.stdout or "").lstrip("\ufeff").strip()
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "pyright", "available": False,
                "error": bad or f"pyright JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for d in data.get("generalDiagnostics", []):
        sev = d.get("severity") or "diagnostic"
        rule = d.get("rule") or sev
        fpath = _rel(d.get("file", ""))
        start = (d.get("range") or {}).get("start") or {}
        by_code[rule] += 1
        counts[f"pyright|{fpath}|{rule}"] += 1
        records.append({"file": fpath, "line": (start.get("line", 0) or 0) + 1,
                        "code": rule, "severity": sev,
                        "message": (d.get("message") or "").replace("\n", " ").strip()})
    return _finalize("pyright", records, by_code, counts, cfg["scan"]["max_items"],
                     summary=data.get("summary", {}))


def run_basedpyright(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """basedpyright：pyright 的严格分支（recommended 档），逼出隐式 Any 与弃用 API。"""
    exe = _script_exe("basedpyright")
    if not exe:
        return {"tool": "basedpyright", "available": False,
                "error": "basedpyright 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    bp = _tool_cfg(cfg, "basedpyright")
    cmd = [exe, "--outputjson", *targets]
    proc = _run(cmd, timeout=int(bp.get("timeout", 900)))
    raw = _first_json(proc.stdout or "", "{}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "basedpyright", "available": False,
                "error": bad or f"basedpyright JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for d in data.get("generalDiagnostics", []):
        sev = d.get("severity") or "diagnostic"
        rule = d.get("rule") or sev
        fpath = _rel(d.get("file", ""))
        start = (d.get("range") or {}).get("start") or {}
        by_code[rule] += 1
        counts[f"basedpyright|{fpath}|{rule}"] += 1
        records.append({"file": fpath, "line": (start.get("line", 0) or 0) + 1,
                        "code": rule, "severity": sev,
                        "message": (d.get("message") or "").replace("\n", " ").strip()})
    return _finalize("basedpyright", records, by_code, counts, cfg["scan"]["max_items"],
                     summary=data.get("summary", {}))


_CODESPELL_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+): (?P<typo>\S+) ==> (?P<fix>.+)$")


def run_codespell(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    c = _tool_cfg(cfg, "codespell")
    cmd = [py, "-m", "codespell_lib"]
    if c.get("builtin"):
        cmd += ["--builtin", str(c["builtin"])]
    if c.get("skip"):
        cmd += ["-S", ",".join(c["skip"])]
    if c.get("ignore_words_list"):
        cmd += ["-L", ",".join(c["ignore_words_list"])]
    cmd += list(targets)
    proc = _run(cmd, timeout=int(c.get("timeout", 300)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _CODESPELL_RE.match(raw.strip())
        if not m:
            continue
        typo = m.group("typo")
        fpath = _rel(m.group("file"))
        by_code[typo] += 1
        counts[f"codespell|{fpath}|{typo}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": typo,
                        "message": f"{typo} ==> {m.group('fix').strip()}"})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "codespell", "available": False, "error": bad}
    return _finalize("codespell", records, by_code, counts, cfg["scan"]["max_items"])


_INTERROGATE_ROW_RE = re.compile(
    r"^\|\s*(?P<name>.+?)\s*\|\s*(?P<status>COVERED|MISSED)\s*\|\s*$")
_INTERROGATE_MODULE_RE = re.compile(r"^(?P<file>.+?) \(module\)$")
_INTERROGATE_FUNC_RE = re.compile(r"^.+? \(L\d+\)$")
_INTERROGATE_RESULT_RE = re.compile(r"RESULT:\s*(?P<state>PASSED|FAILED)\s*\(minimum:\s*[\d.]+%,\s*actual:\s*(?P<actual>[\d.]+)%\)")


def run_interrogate(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    it = _tool_cfg(cfg, "interrogate")
    cmd = [py, "-m", "interrogate", "-vv", "--no-color", *targets]
    proc = _run(cmd, timeout=int(it.get("timeout", 300)))
    out = _strip_ansi(proc.stdout or "")
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    current_file = ""
    for raw in out.splitlines():
        line = raw.rstrip()
        m = _INTERROGATE_ROW_RE.match(line)
        if not m:
            continue
        name, status = m.group("name"), m.group("status")
        mm = _INTERROGATE_MODULE_RE.match(name)
        if mm:
            current_file = mm.group("file")
            continue
        if status == "MISSED" and current_file:
            fpath = current_file
            by_code["missing-docstring"] += 1
            counts[f"interrogate|{fpath}|missing-docstring"] += 1
            records.append({"file": fpath, "line": None, "code": "missing-docstring",
                            "message": name})
    percent = None
    rm = _INTERROGATE_RESULT_RE.search(out)
    if rm:
        percent = float(rm.group("actual"))
    if not records and percent is None:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "interrogate", "available": False, "error": bad}
        # interrogate 遇 BOM 源文件会 ast.parse 崩溃（U+FEFF）并打印 traceback 到 stderr，
        # 此时它"跑了但没结果"——必须显式报错（禁静默兜底），提示去修 BOM 源文件。
        err_blob = proc.stderr or ""
        if "Traceback" in err_blob or "SyntaxError" in err_blob:
            return {"tool": "interrogate", "available": False,
                    "error": "interrogate 解析崩溃（常见于源文件含 UTF-8 BOM）：" +
                             err_blob.strip()[-300:]}
    return _finalize("interrogate", records, by_code, counts, cfg["scan"]["max_items"],
                     percent=percent)


def run_deptry(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    d = _tool_cfg(cfg, "deptry")
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "_deptry_raw.json"
    if json_path.exists():
        json_path.unlink()
    # deptry 以「项目根」为扫描域，目录级排除由 pyproject [tool.deptry].extend_exclude 负责；
    # 因此这里固定扫 '.'（不接受 --targets 子集，否则依赖图会失真）。
    cmd = [py, "-m", "deptry", ".", "-o", str(json_path), "--no-ansi"]
    proc = _run(cmd, timeout=int(d.get("timeout", 600)))
    if not json_path.exists():
        bad = _looks_unavailable(proc)
        return {"tool": "deptry", "available": False,
                "error": bad or "deptry 未生成 JSON 报告",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"tool": "deptry", "available": False, "error": f"deptry JSON 解析失败：{exc}"}
    by_code, counts, records = _parse_deptry(data)
    return _finalize("deptry", records, by_code, counts, cfg["scan"]["max_items"])


def _parse_deptry(data: Any) -> Any:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for item in data if isinstance(data, list) else []:
        err = item.get("error") or {}
        code = err.get("code") or "DEP"
        loc = item.get("location") or {}
        fpath = _rel(loc.get("file", ""))
        by_code[code] += 1
        counts[f"deptry|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": loc.get("line"), "code": code,
                        "message": err.get("message", "")})
    return by_code, counts, records


def run_pip_audit(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    py = _python_exe()
    p = _tool_cfg(cfg, "pip-audit")
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "_pip_audit_raw.json"
    if json_path.exists():
        json_path.unlink()
    req = PROJECT_ROOT / p.get("requirements", "requirements.txt")
    cmd = [py, "-m", "pip_audit"]
    if req.exists():
        cmd += ["-r", str(req)]
    cmd += ["--format", "json", "-o", str(json_path), "--progress-spinner", "off"]
    proc = _run(cmd, timeout=int(p.get("timeout", 600)))
    if not json_path.exists():
        return _pip_audit_missing_report(p, proc)
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"tool": "pip-audit", "available": False, "error": f"pip-audit JSON 解析失败：{exc}"}
    by_code, counts, records = _pip_audit_records(data)
    return _finalize("pip-audit", records, by_code, counts, cfg["scan"]["max_items"])


def _pip_audit_missing_report(p: dict[str, Any], proc: subprocess.CompletedProcess) -> dict[str, Any]:
    bad = _looks_unavailable(proc)
    if bad:
        return {"tool": "pip-audit", "available": False, "error": bad}
    if p.get("offline_tolerant", True):
        # 联网不可用（PyPI 漏洞库拉取失败）不算环境失败，标记 skipped 不判红。
        return {"tool": "pip-audit", "available": True, "skipped": True, "total": 0,
                "by_code": {}, "items": [], "ratchet_counts": {},
                "note": "pip-audit 未产出结果（可能无网络）：" +
                        ((proc.stderr or proc.stdout or "").strip()[-200:])}
    return {"tool": "pip-audit", "available": False,
            "error": "pip-audit 未生成 JSON 报告",
            "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}


def _pip_audit_records(data: dict[str, Any]) -> tuple[Counter, Counter, list[dict[str, Any]]]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for dep in data.get("dependencies", []):
        name = dep.get("name", "?")
        version = dep.get("version", "?")
        for vuln in dep.get("vulns", []):
            vid = vuln.get("id") or "VULN"
            fix = ", ".join(vuln.get("fix_versions") or []) or "无"
            by_code[vid] += 1
            counts[f"pip-audit|{name}|{vid}"] += 1
            records.append({"file": name, "line": None, "code": vid,
                            "message": f"{name}=={version} 修复版本: {fix}"})
    return by_code, counts, records


# ---------------------------------------------------------------------------
# 静态质量组补充：xenon / complexipy / tryceratops
# ---------------------------------------------------------------------------
_XENON_BLOCK_RE = re.compile(
    r'ERROR:xenon:block "(?P<file>.+?):(?P<line>\d+) (?P<name>.+?)" has a rank of (?P<rank>[A-F])')
_XENON_MODULE_RE = re.compile(
    r'ERROR:xenon:module "(?P<file>.+?)" has an average complexity of (?P<rank>[A-F])')
_XENON_AVG_RE = re.compile(r"ERROR:xenon:average complexity is ranked (?P<rank>[A-F])")


def run_xenon(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """xenon：radon 的阈值门禁封装，超阈值即非 0 退出（结果打到 stderr）。"""
    py = _python_exe()
    x = _tool_cfg(cfg, "xenon")
    cmd = [py, "-m", "xenon",
           "--max-absolute", str(x.get("max_absolute", "D")),
           "--max-modules", str(x.get("max_modules", "C")),
           "--max-average", str(x.get("max_average", "C")),
           *targets]
    proc = _run(cmd, timeout=int(x.get("timeout", 300)))
    blob = _strip_ansi((proc.stderr or "") + "\n" + (proc.stdout or ""))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in blob.splitlines():
        line = raw.strip()
        m = _XENON_BLOCK_RE.search(line)
        if m:
            fpath = _rel(m.group("file"))
            rank = m.group("rank")
            code = f"block>={rank}"
            by_code[code] += 1
            counts[f"xenon|{fpath}|{code}"] += 1
            records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                            "message": f"{m.group('name')} 复杂度等级 {rank}"})
            continue
        mm = _XENON_MODULE_RE.search(line)
        if mm:
            fpath = _rel(mm.group("file"))
            code = f"module>={mm.group('rank')}"
            by_code[code] += 1
            counts[f"xenon|{fpath}|{code}"] += 1
            records.append({"file": fpath, "line": None, "code": code,
                            "message": f"模块平均复杂度等级 {mm.group('rank')}"})
            continue
        ma = _XENON_AVG_RE.search(line)
        if ma:
            code = f"average>={ma.group('rank')}"
            by_code[code] += 1
            counts[f"xenon|(project)|{code}"] += 1
            records.append({"file": "(project)", "line": None, "code": code,
                            "message": f"全项目平均复杂度等级 {ma.group('rank')}"})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "xenon", "available": False, "error": bad}
    return _finalize("xenon", records, by_code, counts, cfg["scan"]["max_items"])


def run_complexipy(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """complexipy：认知复杂度（只保留超阈值函数，作为重构优先级信号）。"""
    exe = _script_exe("complexipy")
    if not exe:
        return {"tool": "complexipy", "available": False,
                "error": "complexipy 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    cp = _tool_cfg(cfg, "complexipy")
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "_complexipy_raw.json"
    if json_path.exists():
        json_path.unlink()
    threshold = int(cp.get("max_complexity_allowed", 15))
    # --cache-dir 指向报告目录，避免 complexipy 在项目根生成 .complexipy_cache 污染工作区。
    cmd = [exe, *targets, "--output-format", "json", "--output", str(json_path),
           "--cache-dir", str(report_dir / "_complexipy_cache"),
           "--color", "no", "--quiet"]
    proc = _run(cmd, timeout=int(cp.get("timeout", 300)))
    if not json_path.exists():
        bad = _looks_unavailable(proc)
        return {"tool": "complexipy", "available": False,
                "error": bad or "complexipy 未生成 JSON 报告",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"tool": "complexipy", "available": False, "error": f"complexipy JSON 解析失败：{exc}"}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    functions = data if isinstance(data, list) else []
    for item in functions:
        c = int(item.get("complexity") or 0)
        if c < threshold:
            continue
        fpath = _rel(item.get("path", ""))
        code = f"cognitive>={threshold}"
        by_code[code] += 1
        counts[f"complexipy|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": None, "code": code,
                        "message": f"{item.get('function_name')} 认知复杂度 {c}"})
    return _finalize("complexipy", records, by_code, counts, cfg["scan"]["max_items"],
                     threshold=threshold, functions_scanned=len(functions))


_TRYCERATOPS_HDR_RE = re.compile(r"^\[(?P<code>TRY\d+)\]\s+(?P<msg>.+?)\s*-\s*$")
_TRYCERATOPS_LOC_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+)\s*$")


def run_tryceratops(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """tryceratops：异常处理反模式（输出为「[CODE] 说明 -」+「文件:行:列」两行一组）。"""
    py = _python_exe()
    t = _tool_cfg(cfg, "tryceratops")
    cmd = [py, "-m", "tryceratops", *targets]
    for d in t.get("exclude", []):
        cmd += ["-x", str(d)]
    proc = _run(cmd, timeout=int(t.get("timeout", 300)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    pending: tuple | None = None
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        line = raw.strip()
        hm = _TRYCERATOPS_HDR_RE.match(line)
        if hm:
            pending = (hm.group("code"), hm.group("msg"))
            continue
        lm = _TRYCERATOPS_LOC_RE.match(line)
        if lm and pending:
            code, msg = pending
            fpath = _rel(lm.group("file"))
            by_code[code] += 1
            counts[f"tryceratops|{fpath}|{code}"] += 1
            records.append({"file": fpath, "line": int(lm.group("line")), "code": code,
                            "message": msg})
            pending = None
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "tryceratops", "available": False, "error": bad}
    return _finalize("tryceratops", records, by_code, counts, cfg["scan"]["max_items"])


# ---------------------------------------------------------------------------
# 静态质量组补充：refurb（API 现代化）/ deadcode（AST 死代码）/ pylint（高信号综合）
# ---------------------------------------------------------------------------
_REFURB_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+) \[(?P<code>FURB\d+)\]: (?P<msg>.*)$")


def run_refurb(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """refurb：现代 Python 惯用法/API 现代化建议（输出 `文件:行:列 [FURBxxx]: 说明`）。"""
    exe = _script_exe("refurb")
    if not exe:
        return {"tool": "refurb", "available": False,
                "error": "refurb 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    r = _tool_cfg(cfg, "refurb")
    proc = _run([exe, *targets], timeout=int(r.get("timeout", 600)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _REFURB_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("code")
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"refurb|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg")})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "refurb", "available": False, "error": bad}
    return _finalize("refurb", records, by_code, counts, cfg["scan"]["max_items"])


_DEADCODE_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<code>DC\d+) (?P<msg>.*)$")


def run_deadcode(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """deadcode：AST 作用域级死代码（输出 `文件:行:列: DCxx 说明`；无发现时退出码仍为 0）。"""
    exe = _script_exe("deadcode")
    if not exe:
        return {"tool": "deadcode", "available": False,
                "error": "deadcode 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    d = _tool_cfg(cfg, "deadcode")
    proc = _run([exe, *targets], timeout=int(d.get("timeout", 600)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _DEADCODE_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("code")
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"deadcode|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg")})
    if not records:
        # deadcode 无论有无发现都返回 0，故只能靠「不可用特征」判断环境失败。
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "deadcode", "available": False, "error": bad}
    return _finalize("deadcode", records, by_code, counts, cfg["scan"]["max_items"])


_PYLINT_IGNORE_PATHS = (
    r"(backup_files|\.runtime|\.venv|旧版本|novel_projects|knowledge_base|"
    r"learning_resources|logs|reasoning_logs|task_tracking)")


def run_pylint(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pylint：只取高信号规则（E 错误 + R0801 跨文件重复 + R09xx 设计异味）。

    先 `--disable=all` 清空默认的 C/W 噪音，再按配置 `enable` 打开目标规则，
    最后按 `extra_disable` 关掉与 mypy/pyright 重叠且对动态导入误报高的 E 码。
    """
    py = _python_exe()
    p = _tool_cfg(cfg, "pylint")
    cmd = _pylint_cmd(py, p, targets)
    proc = _run(cmd, timeout=int(p.get("timeout", 1800)))
    raw = (proc.stdout or "").strip()
    if not raw:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "pylint", "available": False, "error": bad}
        raw = "[]"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "pylint", "available": False,
                "error": bad or f"pylint JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    by_code, counts, records = _pylint_records(data)
    return _finalize("pylint", records, by_code, counts, cfg["scan"]["max_items"])


def _pylint_cmd(py: str, p: dict[str, Any], targets: list[str]) -> list[str]:
    cmd = [py, "-m", "pylint", "--output-format=json", "--reports=no", "--score=no",
           "--persistent=no", "--recursive=y", "--disable=all"]
    enable = p.get("enable") or []
    if enable:
        cmd.append("--enable=" + ",".join(enable))
    extra_disable = p.get("extra_disable") or []
    if extra_disable:
        cmd.append("--disable=" + ",".join(extra_disable))
    cmd.append("--min-similarity-lines=" + str(int(p.get("min_similarity_lines", 8))))
    cmd.append("--max-line-length=" + str(int(p.get("max_line_length", 120))))
    cmd.append("--ignore-paths=" + _PYLINT_IGNORE_PATHS)
    cmd += list(targets)
    return cmd


def _pylint_records(data: Any) -> tuple[Counter, Counter, list[dict[str, Any]]]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for it in (data if isinstance(data, list) else []):
        code = it.get("message-id") or it.get("symbol") or "pylint"
        fpath = _rel(it.get("path", ""))
        by_code[code] += 1
        counts[f"pylint|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": it.get("line"), "code": code,
                        "message": it.get("message", "")})
    return by_code, counts, records


# ---------------------------------------------------------------------------
# 安全组补充：semgrep（语义安全规则，本地规则集离线运行）/ detect-secrets（密钥扫描）
# ---------------------------------------------------------------------------
def run_semgrep(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """semgrep：语义/数据流模式匹配（默认用本地规则集，离线可用）。"""
    exe = _script_exe("semgrep")
    if not exe:
        return {"tool": "semgrep", "available": False,
                "error": "semgrep 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    s = _tool_cfg(cfg, "semgrep")
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / "_semgrep_raw.json"
    if json_path.exists():
        json_path.unlink()
    config = str(s.get("config", "tools/semgrep_rules/local.yaml"))
    # 本地规则文件转绝对路径；registry 规则（p/xxx、auto）原样保留。
    cfg_path = PROJECT_ROOT / config
    config_arg = str(cfg_path) if cfg_path.exists() else config
    cmd = [exe, "--config", config_arg, "--json", "-o", str(json_path),
           "--metrics=off", "--disable-version-check", "--no-git-ignore",
           "--quiet", "--no-rewrite-rule-ids", *targets]
    for d in s.get("exclude_dirs", []):
        cmd += ["--exclude", str(d)]
    proc = _run(cmd, timeout=int(s.get("timeout", 900)))
    if not json_path.exists():
        return _semgrep_missing_report(s, proc)
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"tool": "semgrep", "available": False, "error": f"semgrep JSON 解析失败：{exc}"}
    by_code, counts, records = _semgrep_records(data)
    return _finalize("semgrep", records, by_code, counts, cfg["scan"]["max_items"],
                     scan_errors=len(data.get("errors") or []))


def _semgrep_missing_report(s: dict[str, Any], proc: subprocess.CompletedProcess) -> dict[str, Any]:
    bad = _looks_unavailable(proc)
    if bad:
        return {"tool": "semgrep", "available": False, "error": bad}
    if s.get("offline_tolerant", True):
        # 联网 registry 规则拉取失败（无网络）不算环境失败，标记 skipped 不判红。
        return {"tool": "semgrep", "available": True, "skipped": True, "total": 0,
                "by_code": {}, "items": [], "ratchet_counts": {},
                "note": "semgrep 未产出结果（可能规则拉取失败/无网络）：" +
                        ((proc.stderr or proc.stdout or "").strip()[-200:])}
    return {"tool": "semgrep", "available": False, "error": "semgrep 未生成 JSON 报告",
            "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}


def _semgrep_records(data: dict[str, Any]) -> tuple[Counter, Counter, list[dict[str, Any]]]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for r in data.get("results", []):
        rid = r.get("check_id") or "semgrep"
        fpath = _rel(r.get("path", ""))
        start = r.get("start") or {}
        extra = r.get("extra") or {}
        by_code[rid] += 1
        counts[f"semgrep|{fpath}|{rid}"] += 1
        records.append({"file": fpath, "line": start.get("line"), "code": rid,
                        "severity": extra.get("severity"),
                        "message": (extra.get("message") or "").replace("\n", " ").strip()})
    return by_code, counts, records


def run_detect_secrets(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """detect-secrets：密钥/令牌/私钥扫描（正则 + 熵；--all-files 不依赖 git，离线可用）。"""
    exe = _script_exe("detect-secrets")
    if not exe:
        return {"tool": "detect-secrets", "available": False,
                "error": "detect-secrets 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    ds = _tool_cfg(cfg, "detect-secrets")
    cmd = [exe, "scan", "--all-files"]
    if ds.get("exclude_files"):
        cmd += ["--exclude-files", str(ds["exclude_files"])]
    cmd += list(targets)
    proc = _run(cmd, timeout=int(ds.get("timeout", 600)))
    raw = _first_json(proc.stdout or "", "{}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "detect-secrets", "available": False,
                "error": bad or f"detect-secrets JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for fpath_raw, findings in (data.get("results") or {}).items():
        fpath = _rel(fpath_raw)
        for f in findings or []:
            code = f.get("type") or "secret"
            by_code[code] += 1
            counts[f"detect-secrets|{fpath}|{code}"] += 1
            records.append({"file": fpath, "line": f.get("line_number"), "code": code,
                            "message": f"疑似 {code}（仅哈希，不落明文）"})
    return _finalize("detect-secrets", records, by_code, counts, cfg["scan"]["max_items"])


# ---------------------------------------------------------------------------
# 文档拼写组补充：pydocstyle / darglint2 / pymarkdown
# ---------------------------------------------------------------------------
_PYDOCSTYLE_LOC_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+) (?:at|in) .*:\s*$")
_PYDOCSTYLE_CODE_RE = re.compile(r"^\s*(?P<code>D\d{3}):\s*(?P<msg>.+?)\s*$")


def run_pydocstyle(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pydocstyle：PEP257 docstring 规范（输出为「文件:行 at/in ...:」+「Dxxx: 说明」）。"""
    py = _python_exe()
    p = _tool_cfg(cfg, "pydocstyle")
    cmd = [py, "-m", "pydocstyle"]
    if p.get("select"):
        cmd += ["--select=" + ",".join(p["select"])]
    cmd += list(targets)
    proc = _run(cmd, timeout=int(p.get("timeout", 300)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    pending: tuple | None = None
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        line = raw.rstrip()
        lm = _PYDOCSTYLE_LOC_RE.match(line)
        if lm:
            pending = (lm.group("file"), int(lm.group("line")))
            continue
        cm = _PYDOCSTYLE_CODE_RE.match(line)
        if cm and pending:
            fpath = _rel(pending[0])
            code = cm.group("code")
            by_code[code] += 1
            counts[f"pydocstyle|{fpath}|{code}"] += 1
            records.append({"file": fpath, "line": pending[1], "code": code,
                            "message": cm.group("msg")})
            pending = None
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "pydocstyle", "available": False, "error": bad}
    return _finalize("pydocstyle", records, by_code, counts, cfg["scan"]["max_items"])


_DARGLINT_RE = re.compile(
    r"^(?P<file>.+?):(?P<func>[^:]+):(?P<line>\d+): (?P<code>DAR\d+): (?P<msg>.*)$")


def run_darglint2(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """darglint2：docstring 与函数签名一致性（输出 `文件:函数:行: DARxxx: 说明`）。"""
    exe = _script_exe("darglint2")
    if not exe:
        return {"tool": "darglint2", "available": False,
                "error": "darglint2 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    d = _tool_cfg(cfg, "darglint2")
    proc = _run([exe, *targets], timeout=int(d.get("timeout", 1200)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _DARGLINT_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("code")
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"darglint2|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": f"{m.group('func')}: {m.group('msg')}"})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "darglint2", "available": False, "error": bad}
    return _finalize("darglint2", records, by_code, counts, cfg["scan"]["max_items"])


_PYMARKDOWN_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<code>MD\d+): (?P<msg>.+?)(?: \([^)]+\))?$")


def run_pymarkdown(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pymarkdown：Markdown 规范（`-d 规则` 为全局选项，须置于 scan 子命令之前）。

    只扫配置 targets（默认顶层 . 与 docs/），非递归，避免进入 .runtime/build 造成污染。
    """
    exe = _script_exe("pymarkdown")
    if not exe:
        return {"tool": "pymarkdown", "available": False,
                "error": "pymarkdown 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    pm = _tool_cfg(cfg, "pymarkdown")
    cmd = [exe]
    if pm.get("disable_rules"):
        cmd += ["-d", ",".join(pm["disable_rules"])]
    cmd.append("scan")
    cmd += [str(t) for t in (pm.get("targets") or ["."])]
    proc = _run(cmd, timeout=int(pm.get("timeout", 600)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _PYMARKDOWN_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("code")
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"pymarkdown|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg")})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "pymarkdown", "available": False, "error": bad}
    return _finalize("pymarkdown", records, by_code, counts, cfg["scan"]["max_items"])


# ---------------------------------------------------------------------------
# 依赖卫生组补充：pipdeptree / pip-licenses
# ---------------------------------------------------------------------------
def run_pipdeptree(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pipdeptree：比对依赖树中 required_version 与 installed_version，找版本冲突。"""
    py = _python_exe()
    p = _tool_cfg(cfg, "pipdeptree")
    proc = _run([py, "-m", "pipdeptree", "--json"], timeout=int(p.get("timeout", 300)))
    raw = (proc.stdout or "").strip()
    try:
        data = json.loads(raw or "[]")
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "pipdeptree", "available": False,
                "error": bad or f"pipdeptree JSON 解析失败：{exc}",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    try:
        from packaging.specifiers import SpecifierSet
    except ModuleNotFoundError:
        return {"tool": "pipdeptree", "available": False,
                "error": "缺少 packaging 库，无法比对依赖版本约束"}
    by_code, counts, records = _pipdeptree_conflicts(data, SpecifierSet)
    return _finalize("pipdeptree", records, by_code, counts, cfg["scan"]["max_items"])


def _pipdeptree_conflicts(data: Any, specifier_cls: Any) -> tuple[Counter, Counter, list[dict[str, Any]]]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for node in (data if isinstance(data, list) else []):
        pkg = node.get("package") or {}
        pname = pkg.get("package_name", "?")
        for dep in node.get("dependencies", []):
            rec = _pipdeptree_dep_record(pname, dep, specifier_cls)
            if rec is None:
                continue
            code = rec["code"]
            by_code[code] += 1
            counts[f"pipdeptree|{rec['file']}|{code}"] += 1
            records.append(rec)
    return by_code, counts, records


def _pipdeptree_dep_record(pname: str, dep: dict[str, Any],
                           specifier_cls: Any) -> dict[str, Any] | None:
    req = (dep.get("required_version") or "").strip()
    installed = dep.get("installed_version")
    if not req or req.lower() == "any" or installed is None:
        return None
    try:
        ok = specifier_cls(req).contains(str(installed))
    except Exception:
        return None
    if ok:
        return None
    dname = dep.get("package_name", "?")
    code = "conflict"
    return {"file": dname, "line": None, "code": code,
            "message": f"{pname} 要求 {dname}{req}，实际安装 {installed}"}


def run_pip_licenses(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pip-licenses：依赖许可证清单与合规审计（未知许可证 / 命中 deny 的强 copyleft）。"""
    exe = _script_exe("pip-licenses")
    if not exe:
        return {"tool": "pip-licenses", "available": False,
                "error": "pip-licenses 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    pl = _tool_cfg(cfg, "pip-licenses")
    proc = _run([exe, "--format=json"], timeout=int(pl.get("timeout", 300)))
    raw = _first_json(proc.stdout or "", "[]")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "pip-licenses", "available": False,
                "error": bad or f"pip-licenses JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    deny = [re.compile(p) for p in (pl.get("deny_patterns") or [])]
    by_code, counts, records, total = _pip_licenses_records(data, deny)
    return _finalize("pip-licenses", records, by_code, counts, cfg["scan"]["max_items"],
                     packages_scanned=total)


def _pip_licenses_records(data: Any, deny: list[Any],
                          ) -> tuple[Counter, Counter, list[dict[str, Any]], int]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    total = 0
    for item in (data if isinstance(data, list) else []):
        name = item.get("Name", "?")
        lic = (item.get("License") or "").strip()
        total += 1
        if not lic or lic.upper() in ("UNKNOWN", "NONE"):
            code = "license-unknown"
        elif any(p.search(lic) for p in deny):
            code = "license-denied"
        else:
            continue
        by_code[code] += 1
        counts[f"pip-licenses|{name}|{code}"] += 1
        records.append({"file": name, "line": None, "code": code,
                        "message": f"{name} {item.get('Version', '')} 许可证：{lic or '未知'}"})
    return by_code, counts, records, total


# ---------------------------------------------------------------------------
# 架构组：import-linter（分层契约）
# ---------------------------------------------------------------------------
_IL_CONTRACT_RE = re.compile(r"^(?P<name>.+?) (?P<state>KEPT|BROKEN)\s*$")
_IL_DETAIL_RE = re.compile(r"^\s*-\s+(?P<detail>.+)$")


def run_import_linter(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """import-linter：分层契约强制（契约声明在 pyproject.toml [tool.importlinter]）。

    输出契约行以 `KEPT` / `BROKEN` 结尾；BROKEN 契约下方缩进的 `- a -> b (l.N)` 为越界明细。
    """
    exe = _script_exe("import-linter")
    if not exe:
        return {"tool": "import-linter", "available": False,
                "error": "lint-imports 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    il = _tool_cfg(cfg, "import-linter")
    cmd = [exe]
    if il.get("no_logo", True):
        cmd.append("--no-logo")
    if il.get("no_cache", True):
        cmd.append("--no-cache")
    proc = _run(cmd, timeout=int(il.get("timeout", 300)))
    blob = _strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or ""))
    broken = _il_parse_broken(blob)
    by_code, counts, records = _il_records(broken)
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "import-linter", "available": False, "error": bad}
    return _finalize("import-linter", records, by_code, counts, cfg["scan"]["max_items"],
                     returncode=proc.returncode)


def _il_parse_broken(blob: str) -> list[tuple]:
    broken: list[tuple] = []
    current: tuple | None = None
    for raw in blob.splitlines():
        line = raw.rstrip()
        m = _IL_CONTRACT_RE.match(line.strip())
        if m:
            if m.group("state") == "BROKEN":
                current = (m.group("name"), [])
                broken.append(current)
            else:
                current = None
            continue
        dm = _IL_DETAIL_RE.match(line)
        if dm and current is not None:
            current[1].append(dm.group("detail").strip())
    return broken


def _il_records(broken: list[tuple]) -> tuple[Counter, Counter, list[dict[str, Any]]]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for name, details in broken:
        by_code["broken"] += 1
        counts[f"import-linter|{name}|broken"] += 1
        records.append({"file": name, "line": None, "code": "broken",
                        "message": "；".join(details) if details else "契约未通过"})
    return by_code, counts, records


def run_coverage(cfg: dict[str, Any]) -> dict[str, Any]:
    py = _python_exe()
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)
    cov_json = report_dir / "coverage.json"
    cmd = [py, "-m", "pytest", "-q",
           "--cov=" + ",".join(cfg["coverage"]["source"]),
           f"--cov-report=json:{cov_json}"]
    fail_under = int(cfg["coverage"].get("fail_under") or 0)
    if fail_under > 0:
        cmd.append(f"--cov-fail-under={fail_under}")
    proc = _run(cmd, timeout=3600)
    if not cov_json.exists():
        return {"tool": "coverage", "available": False, "error": "coverage.json 未生成",
                "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    data = json.loads(cov_json.read_text(encoding="utf-8"))
    totals = data.get("totals", {})
    return {"tool": "coverage", "available": True,
            "percent": round(totals.get("percent_covered", 0.0), 2),
            "num_statements": totals.get("num_statements"),
            "missing_lines": totals.get("missing_lines"),
            "pytest_returncode": proc.returncode,
            "ratchet_counts": {}}


# ---------------------------------------------------------------------------
# 第三批工具：静态质量补充（vermin / lizard / pygount）
# ---------------------------------------------------------------------------
_VERMIN_RE = re.compile(
    r"^(?P<file>(?:[A-Za-z]:)?[^:]*):(?P<line>\d*):(?P<col>\d*):"
    r"(?P<py2>[^:]*):(?P<py3>[^:]*):(?P<feature>.*)$")


def _ver_num(spec: str) -> tuple | None:
    """把 vermin 的版本串（`3.7` / `!2` / ``）转成可比较的 (major, minor) 元组。"""
    m = re.search(r"(\d+)\.(\d+)", spec or "")
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)", spec or "")
    return (int(m.group(1)), 0) if m else None


def _vermin_scan_lines(blob: str, target_ver: tuple) -> tuple:
    """解析 vermin parsable 输出，返回 (records, counts, by_code, max_py3)。"""
    records: list[dict[str, Any]] = []
    counts: Counter = Counter()
    by_code: Counter = Counter()
    max_py3: tuple | None = None
    code = f"py3>{target_ver[0]}.{target_ver[1]}"
    for raw in blob.splitlines():
        m = _VERMIN_RE.match(raw.strip())
        if not m:
            continue
        py3 = _ver_num(m.group("py3"))
        if py3 and (max_py3 is None or py3 > max_py3):
            max_py3 = py3
        if not py3 or py3 <= target_ver:
            continue
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"vermin|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line") or 0) or None,
                        "code": code,
                        "message": f"需要 Python {m.group('py3')}：{m.group('feature').strip()}"})
    return records, counts, by_code, max_py3


def run_vermin(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """vermin：探测代码所需的最低 Python 版本，并列出超出目标版本的语法特性。

    目标版本取自 [vermin].target（本项目 requires-python>=3.11）。parsable 输出形如
    `文件:行:列:py2:py3:特性`（Windows 盘符含冒号，故用「盘符+无冒号路径」正则兜住）。
    超出目标版本的行计为问题；同时记录全局所需最低版本，便于发现"误用高版本语法"。
    """
    exe = _script_exe("vermin")
    if not exe:
        return {"tool": "vermin", "available": False, "error": "vermin 可执行文件未找到"}
    v = _tool_cfg(cfg, "vermin")
    target_ver = _ver_num(str(v.get("target", "3.11"))) or (3, 11)
    exclude = set(v.get("exclude", []))
    paths = [t for t in targets if t not in exclude] or list(targets)
    proc = _run([exe, "--format", "parsable", *paths], timeout=int(v.get("timeout", 600)))
    records, counts, by_code, max_py3 = _vermin_scan_lines(
        _strip_ansi(proc.stdout or ""), target_ver)
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "vermin", "available": False, "error": bad}
    req = f"{max_py3[0]}.{max_py3[1]}" if max_py3 else "unknown"
    return _finalize("vermin", records, by_code, counts, cfg["scan"]["max_items"],
                     target=f"{target_ver[0]}.{target_ver[1]}", required_python=req)


def _lizard_parse_row(parts: list[str]) -> dict[str, Any] | None:
    """解析 lizard CSV 单行；表头 / 列数不足 / 非数字均返回 None。"""
    if len(parts) < 11 or parts[0].strip() == "NLOC":
        return None
    try:
        nloc, ccn, token, params, length = (int((parts[i] or "0").strip()) for i in range(5))
        start = int((parts[9] or "0").strip())
    except ValueError:
        return None
    return {"file": _rel(parts[6]), "name": parts[7], "line": start, "ccn": ccn,
            "length": length, "params": params, "nloc": nloc, "tokens": token}


def _lizard_violation(func: dict[str, Any], ccn_max: int, len_max: int, arg_max: int) -> str | None:
    """按阈值判定违规规则码；未超阈值返回 None（CCN 优先于长度优先于参数）。"""
    if func["ccn"] > ccn_max:
        return f"ccn>{ccn_max}"
    if func["length"] > len_max:
        return f"length>{len_max}"
    if func["params"] > arg_max:
        return f"params>{arg_max}"
    return None


def run_lizard(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """lizard：多语言圈复杂度 / 函数长度 / 参数个数。

    `--csv` 列序（见 lizard_ext/csvoutput.py）：NLOC, CCN, token, PARAM, length,
    location, file, function, long_name, start, end。long_name 内含逗号且带引号，
    故用 csv 模块解析而非裸 split。仅把超阈值函数计为问题。
    """
    exe = _script_exe("lizard")
    if not exe:
        return {"tool": "lizard", "available": False, "error": "lizard 可执行文件未找到"}
    lz = _tool_cfg(cfg, "lizard")
    ccn_max = int(lz.get("ccn", 15))
    len_max = int(lz.get("length", 200))
    arg_max = int(lz.get("arguments", 10))
    cmd = [exe, "--csv"]
    for lang in lz.get("languages", ["python"]):
        cmd += ["-l", lang]
    cmd += [*targets]
    proc = _run(cmd, timeout=int(lz.get("timeout", 600)))
    if not (proc.stdout or "").strip():
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "lizard", "available": False, "error": bad}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    all_funcs: list[dict[str, Any]] = []
    for parts in csv.reader(io.StringIO(_strip_ansi(proc.stdout or ""))):
        func = _lizard_parse_row(parts)
        if not func:
            continue
        all_funcs.append(func)
        code = _lizard_violation(func, ccn_max, len_max, arg_max)
        if not code:
            continue
        by_code[code] += 1
        counts[f"lizard|{func['file']}|{code}"] += 1
        records.append({"file": func["file"], "line": func["line"], "code": code,
                        "message": f"{func['name']}：CCN={func['ccn']}，"
                                   f"长度={func['length']}，参数={func['params']}"})
    worst = sorted(all_funcs, key=lambda f: (-f["ccn"], -f["length"]))[: int(lz.get("worst_limit", 40))]
    return _finalize("lizard", records, by_code, counts, cfg["scan"]["max_items"],
                     functions_total=len(all_funcs), worst=worst,
                     thresholds={"ccn": ccn_max, "length": len_max, "arguments": arg_max})


def _pygount_record(f: dict[str, Any], min_code: int) -> dict[str, Any] | None:
    """把单文件统计转为问题记录；非 Python / 不可计 / 达标 / 有注释均返回 None。"""
    if f.get("language") != "Python" or not f.get("isCountable"):
        return None
    code_lines = int(f.get("codeCount", 0))
    doc_lines = int(f.get("documentationCount", 0))
    if code_lines < min_code or doc_lines > 0:
        return None
    return {"file": _rel(f.get("path", "")), "line": None, "code": "no-doc-comment",
            "message": f"{code_lines} 行代码、0 行注释/文档"}


def _pygount_load(proc: subprocess.CompletedProcess, tool: str) -> tuple:
    """解析 pygount JSON；失败返回 (None, 错误结果字典)。"""
    try:
        data = json.loads(_first_json(proc.stdout or "", "{}"))
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return None, {"tool": tool, "available": False,
                      "error": bad or f"pygount JSON 解析失败：{exc}",
                      "raw_tail": ((proc.stdout or "") + (proc.stderr or ""))[-800:]}
    return data, None


def _pygount_scan(data: dict[str, Any], min_code: int) -> tuple:
    """遍历 pygount 文件列表，返回 (by_code, counts, records)。"""
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for f in data.get("files", []):
        rec = _pygount_record(f, min_code)
        if not rec:
            continue
        by_code["no-doc-comment"] += 1
        counts[f"pygount|{rec['file']}|no-doc-comment"] += 1
        records.append(rec)
    return by_code, counts, records


def run_pygount(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pygount：代码行 / 注释行 / 空行统计（含文档占比）。

    pygount 依赖 gitpython，本机无 git 时导入即抛 `Bad git executable`——
    用 GIT_PYTHON_REFRESH=quiet 静默绕过（本项目统计不依赖 git）。
    问题口径：Python 文件中「代码行 ≥ min_code_lines 且注释/文档行 = 0」的文件。
    """
    exe = _script_exe("pygount")
    if not exe:
        return {"tool": "pygount", "available": False, "error": "pygount 可执行文件未找到"}
    pg = _tool_cfg(cfg, "pygount")
    exclude = set(pg.get("exclude_dirs", []))
    paths = [t for t in targets if t not in exclude] or list(targets)
    cmd = [exe, "--format=json", *paths]
    proc = _run(cmd, timeout=int(pg.get("timeout", 600)),
                env_extra={"GIT_PYTHON_REFRESH": "quiet"})
    data, err = _pygount_load(proc, "pygount")
    if err:
        return err
    min_code = int(pg.get("min_code_lines", 50))
    summary = data.get("summary", {}) or {}
    by_code, counts, records = _pygount_scan(data, min_code)
    return _finalize("pygount", records, by_code, counts, cfg["scan"]["max_items"],
                     statistics={
                         "total_code": summary.get("totalCodeCount"),
                         "total_doc": summary.get("totalDocumentationCount"),
                         "total_empty": summary.get("totalEmptyCount"),
                         "doc_percent": round(summary.get("totalDocumentationPercentage") or 0.0, 2),
                         "files": summary.get("totalFileCount"),
                     },
                     by_language=data.get("languages", []))


# ---------------------------------------------------------------------------
# 第三批工具：安全补充（dlint）
# ---------------------------------------------------------------------------
_FLAKE8_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<code>DUO\d+) (?P<msg>.*)$")


def run_dlint(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """dlint：flake8 插件，补齐 ruff 未覆盖的危险坏味道规则（DUO 系列）。

    `--isolated` 忽略任何外部 flake8 配置，保证口径只由本扫描器决定；
    `--select=DUO` 只保留 dlint 规则码（E999 等其它码在解析层被丢弃）。
    """
    exe = _script_exe("dlint")
    if not exe:
        return {"tool": "dlint", "available": False, "error": "flake8 可执行文件未找到"}
    dl = _tool_cfg(cfg, "dlint")
    exclude = set(dl.get("exclude", []))
    paths = [t for t in targets if t not in exclude] or list(targets)
    cmd = [exe, "--isolated", "--select=" + ",".join(dl.get("select", ["DUO"])),
           "--format=default", *paths]
    proc = _run(cmd, timeout=int(dl.get("timeout", 600)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _FLAKE8_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("code")
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"dlint|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg").strip()})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "dlint", "available": False, "error": bad}
    return _finalize("dlint", records, by_code, counts, cfg["scan"]["max_items"])


# ---------------------------------------------------------------------------
# 第三批工具：架构补充（pycycle / pydeps / importtime）
# ---------------------------------------------------------------------------
_PYCYCLE_PATH_RE = re.compile(r"(?P<path>[A-Za-z]:[\\/][^\s:]+?\.py|[\w./\\-]+\.py)")


def run_pycycle(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pycycle：循环导入检测（基于 AST，不执行代码）。

    pycycle 的 `--here` 以 cwd（本项目根）为扫描根，`--ignore` 排除非目标目录。
    pycycle 0.0.8 对个别 Python 3 文件会解析失败并抛异常——按「跳过并标注」处理，
    不判环境失败（循环依赖另有 pydeps 兜底）。
    """
    exe = _script_exe("pycycle")
    if not exe:
        return {"tool": "pycycle", "available": False, "error": "pycycle 可执行文件未找到"}
    pc = _tool_cfg(cfg, "pycycle")
    cmd = [exe, "--here", "--ignore", ",".join(pc.get("ignore", []))]
    proc = _run(cmd, timeout=int(pc.get("timeout", 600)))
    blob = _strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or ""))
    low = blob.lower()
    if "no cycles here" in low:
        return _finalize("pycycle", [], Counter(), Counter(), cfg["scan"]["max_items"],
                         status="clean")
    if "traceback" in low or "parsing of file failed" in low:
        return {"tool": "pycycle", "available": True, "skipped": True,
                "note": "pycycle 解析异常（AST/编码），已跳过；环检测见 pydeps",
                "total": 0, "by_code": {}, "items": [], "ratchet_counts": {},
                "raw_tail": blob[-1200:]}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in blob.splitlines():
        m = _PYCYCLE_PATH_RE.search(raw)
        if not m:
            continue
        fpath = _rel(m.group("path"))
        by_code["cycle"] += 1
        counts[f"pycycle|{fpath}|cycle"] += 1
        records.append({"file": fpath, "line": None, "code": "cycle",
                        "message": "参与循环导入"})
    return _finalize("pycycle", records, by_code, counts, cfg["scan"]["max_items"])


def _pop_scc(stack: list[str], on_stack: set, node: str) -> list[str]:
    """从栈顶弹出直到 node，收集一个强连通分量。"""
    comp: list[str] = []
    while True:
        w = stack.pop()
        on_stack.discard(w)
        comp.append(w)
        if w == node:
            break
    return comp


def _tarjan_scc(graph: dict[str, list[str]]) -> list[list[str]]:
    """迭代版 Tarjan 强连通分量（避免深图触发递归上限）。"""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set = set()
    stack: list[str] = []
    result: list[list[str]] = []
    idx = 0
    for root in list(graph):
        if root in index:
            continue
        index[root] = low[root] = idx
        idx += 1
        stack.append(root)
        on_stack.add(root)
        work = [(root, iter(graph.get(root, [])))]
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = idx
                    idx += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(graph.get(nxt, []))))
                    advanced = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            work.pop()
            if low[node] == index[node]:
                result.append(_pop_scc(stack, on_stack, node))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return result


def _resolve_scan_roots(configured: list[str] | None, targets: list[str]) -> list[str]:
    """优先用配置指定的目标目录（须存在），否则回退到扫描目标中的目录。"""
    roots = [t for t in (configured or []) if (PROJECT_ROOT / t).exists()]
    return roots or [t for t in targets if (PROJECT_ROOT / t).is_dir()]


def _pydeps_collect(exe: str, roots: list[str], timeout: int) -> tuple:
    """对每个根目录采集 pydeps 依赖图，返回 (合并图, 失败说明列表)。"""
    graph_all: dict[str, dict[str, Any]] = {}
    failures: list[str] = []
    for root in roots:
        try:
            proc = _run([exe, "--show-deps", "--no-output", root], timeout=timeout)
        except subprocess.TimeoutExpired:
            failures.append(f"{root}: 分析超时")
            continue
        try:
            data = json.loads(_first_json(proc.stdout or "", "{}"))
        except json.JSONDecodeError as exc:
            failures.append(f"{root}: JSON 解析失败（{exc}）")
            continue
        if isinstance(data, dict):
            graph_all.update(data)
    return graph_all, failures


def _pydeps_internal(graph_all: dict[str, dict[str, Any]]) -> dict[str, str]:
    """筛出项目内部模块（排除站点包/运行时/上级路径），返回 模块名→相对路径。"""
    internal: dict[str, str] = {}
    for name, info in graph_all.items():
        path = (info or {}).get("path")
        if not path:
            continue
        rp = _rel(path)
        if rp.startswith("..") or "site-packages" in rp or ".runtime" in rp or ".venv" in rp:
            continue
        internal[name] = rp
    return internal


def _pydeps_cycles(internal: dict[str, str], graph_all: dict[str, dict[str, Any]]) -> list[list[str]]:
    """在内部模块图上求强连通分量，返回长度 >1 的环。"""
    graph: dict[str, list[str]] = {
        name: [i for i in (graph_all.get(name) or {}).get("imports", []) if i in internal]
        for name in internal
    }
    return [c for c in _tarjan_scc(graph) if len(c) > 1]


def run_pydeps(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pydeps：模块依赖图 + 环检测。

    `--show-cycles` 只服务图形输出、stdout 无内容，故改用 `--show-deps` 拿依赖图 JSON，
    在本扫描器内对「项目内部模块」构建有向图并跑 Tarjan 求强连通分量（>1 即循环依赖）。
    输出 JSON 带 UTF-8 BOM，先 lstrip 再解析。
    """
    exe = _script_exe("pydeps")
    if not exe:
        return {"tool": "pydeps", "available": False, "error": "pydeps 可执行文件未找到"}
    pd = _tool_cfg(cfg, "pydeps")
    roots = _resolve_scan_roots(pd.get("targets"), targets)
    if not roots:
        return {"tool": "pydeps", "available": True, "skipped": True,
                "note": "无可用扫描目标", "total": 0, "by_code": {}, "items": [],
                "ratchet_counts": {}}
    graph_all, failures = _pydeps_collect(exe, roots, int(pd.get("timeout", 900)))
    if not graph_all:
        return {"tool": "pydeps", "available": True, "skipped": True,
                "note": "依赖图未采集到：" + ("；".join(failures) or "无数据"),
                "total": 0, "by_code": {}, "items": [], "ratchet_counts": {},
                "failures": failures}
    internal = _pydeps_internal(graph_all)
    cycles = _pydeps_cycles(internal, graph_all)
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for comp in cycles:
        names = sorted(comp)
        key = "→".join(names)
        by_code["cycle"] += 1
        counts[f"pydeps|{key}|cycle"] += 1
        records.append({"file": internal.get(names[0], names[0]), "line": None,
                        "code": "cycle", "message": "循环依赖：" + key})
    return _finalize("pydeps", records, by_code, counts, cfg["scan"]["max_items"],
                     modules_analyzed=len(internal), cycles=len(cycles),
                     failures=failures)


_IMPORTTIME_RE = re.compile(
    r"^import time:\s*(?P<self>\d+)\s*\|\s*(?P<cum>\d+)\s*\|\s*(?P<name>\S.*)$")


def _importtime_parse(stderr: str, root: str) -> list[dict[str, Any]]:
    """解析 `-X importtime` 的 stderr 行，返回该根的模块耗时列表。"""
    out: list[dict[str, Any]] = []
    for raw in (stderr or "").splitlines():
        m = _IMPORTTIME_RE.match(raw.rstrip())
        if not m:
            continue
        out.append({"target": root, "module": m.group("name").strip(),
                    "self_ms": round(int(m.group("self")) / 1000.0, 2),
                    "cumulative_ms": round(int(m.group("cum")) / 1000.0, 2)})
    return out


def _importtime_collect(py: str, roots: list[str], timeout: int) -> tuple:
    """对每个根目录在独立子进程导入一次，返回 (模块耗时列表, 失败说明列表)。"""
    modules: list[dict[str, Any]] = []
    failures: list[str] = []
    for root in roots:
        try:
            proc = _run([py, "-X", "importtime", "-c", f"import {root}"], timeout=timeout)
        except subprocess.TimeoutExpired:
            failures.append(f"{root}: 导入超时")
            continue
        found = _importtime_parse(proc.stderr or "", root)
        if found:
            modules.extend(found)
        else:
            failures.append(f"{root}: 未采集到导入耗时（returncode={proc.returncode}）")
    return modules, failures


def run_importtime(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """importtime：模块导入耗时排行（用 CPython 内建 `-X importtime`）。

    importtime 包无 CLI，其本质是对「导入耗时」的封装；这里直接用解释器内建的
    `-X importtime` 采集（更完整：给出 self/cumulative 全树），对每个目标包在
    独立子进程里导入一次，解析 stderr 的 `import time: self | cumulative | name`。
    导入项目包会执行其 __init__（可能有副作用/较慢）——失败或超时按「跳过并标注」处理。
    """
    py = _python_exe()
    it = _tool_cfg(cfg, "importtime")
    roots = _resolve_scan_roots(it.get("targets"), targets)
    if not roots:
        return {"tool": "importtime", "available": True, "skipped": True,
                "note": "无可用导入目标", "total": 0, "by_code": {}, "items": [],
                "ratchet_counts": {}}
    min_self_ms = float(it.get("min_self_ms", 20.0))
    top_n = int(it.get("top_n", 40))
    modules, failures = _importtime_collect(py, roots, int(it.get("timeout", 900)))
    if not modules:
        return {"tool": "importtime", "available": True, "skipped": True,
                "note": "导入耗时未采集到：" + ("；".join(failures) or "无数据"),
                "total": 0, "by_code": {}, "items": [], "ratchet_counts": {},
                "failures": failures}
    modules.sort(key=lambda m: -m["self_ms"])
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for m in modules:
        if m["self_ms"] < min_self_ms:
            continue
        by_code["slow-import"] += 1
        counts[f"importtime|{m['module']}|slow-import"] += 1
        records.append({"file": m["module"], "line": None, "code": "slow-import",
                        "message": f"自耗时 {m['self_ms']}ms（累计 {m['cumulative_ms']}ms，"
                                   f"来源 import {m['target']}）"})
    return _finalize("importtime", records, by_code, counts, cfg["scan"]["max_items"],
                     top_modules=modules[:top_n], min_self_ms=min_self_ms,
                     failures=failures)


# ---------------------------------------------------------------------------
# 第四批工具：注释代码（eradicate）/ 类内聚度（cohesion）/ 文档签名一致性（pydoclint）
# ---------------------------------------------------------------------------
def _bool_str(value: Any) -> str:
    """把配置里的布尔值转成 pydoclint 需要的 True/False 字面量。"""
    return "True" if value else "False"


def _iter_py_files(targets: list[str], exclude: set) -> list[Path]:
    """展开 targets 为 .py 文件清单，排除 exclude 命名的目录段与 __pycache__。"""
    out: list[Path] = []
    for t in targets:
        p = PROJECT_ROOT / t
        if p.is_file() and p.suffix == ".py":
            out.append(p)
            continue
        if not p.is_dir():
            continue
        for f in p.rglob("*.py"):
            try:
                parts = set(f.relative_to(PROJECT_ROOT).parts)
            except ValueError:
                continue
            if parts & exclude or "__pycache__" in parts:
                continue
            out.append(f)
    return out


def _eradicate_lines(er_mod: Any, path: Path, aggressive: bool) -> list[int]:
    """返回该文件中疑似注释掉代码的行号；读取/解析失败返回空列表。"""
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
        return sorted(er_mod.Eradicator().commented_out_code_line_numbers(
            src, aggressive=aggressive))
    except Exception:
        return []


def run_eradicate(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """eradicate：检测被注释掉的代码（vulture/deadcode 只看活代码，本工具补注释残留）。

    eradicate 的 CLI 只输出 diff / 退出码，没有「文件:行」清单，故直接用其 API
    `Eradicator().commented_out_code_line_numbers()` 取行号（纯 tokenize，无副作用、
    不修改文件）。
    """
    try:
        import eradicate as er_mod
    except ImportError as exc:
        return {"tool": "eradicate", "available": False, "error": f"eradicate 未安装：{exc}"}
    ec = _tool_cfg(cfg, "eradicate")
    exclude = set(ec.get("exclude", []))
    aggressive = bool(ec.get("aggressive", True))
    max_per_file = int(ec.get("max_per_file", 50))
    files = _iter_py_files(targets, exclude)
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for path in files:
        nums = _eradicate_lines(er_mod, path, aggressive)
        if not nums:
            continue
        rel = _rel(str(path))
        lines = _read_lines(path)
        for n in nums[:max_per_file]:
            snippet = lines[n - 1].strip()[:120] if 0 < n <= len(lines) else ""
            by_code["commented-code"] += 1
            counts[f"eradicate|{rel}|commented-code"] += 1
            records.append({"file": rel, "line": n, "code": "commented-code",
                            "message": f"疑似注释掉的代码：{snippet}"})
    return _finalize("eradicate", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=len(files))


def _read_lines(path: Path) -> list[str]:
    """读文件为行列表；失败返回空列表（供摘录原文用，不影响检测）。"""
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


_COHESION_FILE_RE = re.compile(r"^File:\s*(.+)$")
_COHESION_CLASS_RE = re.compile(r"^\s*Class:\s*(?P<name>.+?)\s*\((?P<line>\d+):\d+\)\s*$")
_COHESION_TOTAL_RE = re.compile(r"^\s*Total:\s*(?P<pct>[\d.]+)%\s*$")


def _cohesion_parse(stdout: str, threshold: float) -> list[dict[str, Any]]:
    """解析 cohesion 文本输出，返回内聚度低于阈值的类记录。

    输出层级：`File: x.py` → `  Class: N (line:0)` → `    Total: 66.67%`；
    文件名与类名用缩进区分，按行维护当前上下文。
    """
    cur_file = ""
    cur_class = ""
    cur_line = 0
    out: list[dict[str, Any]] = []
    for raw in _strip_ansi(stdout).splitlines():
        mf = _COHESION_FILE_RE.match(raw)
        if mf:
            cur_file = _rel(mf.group(1).strip())
            continue
        mc = _COHESION_CLASS_RE.match(raw)
        if mc:
            cur_class = mc.group("name").strip()
            cur_line = int(mc.group("line"))
            continue
        mt = _COHESION_TOTAL_RE.match(raw)
        if mt and float(mt.group("pct")) < threshold:
            out.append({"file": cur_file, "line": cur_line, "code": "low-cohesion",
                        "message": f"类 {cur_class} 内聚度 {mt.group('pct')}%"
                                   f"（阈值 {threshold}%）"})
    return out


def _cohesion_collect(exe: str, dirs: list[str], threshold: float,
                      timeout: int) -> tuple:
    """逐目录调用 cohesion 并解析，返回 (记录列表, 失败说明列表)。"""
    records: list[dict[str, Any]] = []
    failures: list[str] = []
    for d in dirs:
        proc = _run([exe, "-d", d, "-b", str(int(threshold))], timeout=timeout)
        blob = (proc.stdout or "") + "\n" + (proc.stderr or "")
        found = _cohesion_parse(blob, threshold)
        if found:
            records.extend(found)
            continue
        if not blob.strip():
            failures.append(f"{d}: {_looks_unavailable(proc) or '无输出'}")
    return records, failures


def run_cohesion(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """cohesion：类内聚度（LCOM 变体），标出「方法间几乎不共享属性」的低内聚类。

    radon/lizard 只看函数级复杂度，本工具补「类设计」维度。`-b` 让 cohesion 只输出
    低于阈值的类（降噪），解析层再做一次阈值过滤双保险。cohesion 仅接受单一 `-d`
    目录，故按目录逐个调用。
    """
    exe = _script_exe("cohesion")
    if not exe:
        return {"tool": "cohesion", "available": False, "error": "cohesion 可执行文件未找到"}
    ch = _tool_cfg(cfg, "cohesion")
    threshold = float(ch.get("threshold", 60))
    exclude = set(ch.get("exclude", []))
    dirs = [t for t in targets if t not in exclude and (PROJECT_ROOT / t).is_dir()]
    if not dirs:
        return _skip_result("cohesion", "无可用扫描目录")
    records, failures = _cohesion_collect(exe, dirs, threshold,
                                          int(ch.get("timeout", 600)))
    if failures and not records:
        return {"tool": "cohesion", "available": True, "skipped": True,
                "note": "cohesion 未采集到结果：" + "；".join(failures),
                "total": 0, "by_code": {}, "items": [], "ratchet_counts": {},
                "failures": failures}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    for rec in records:
        by_code[rec["code"]] += 1
        counts[f"cohesion|{rec['file']}|{rec['code']}"] += 1
    return _finalize("cohesion", records, by_code, counts, cfg["scan"]["max_items"],
                     threshold=threshold, failures=failures)


_PYDOCLINT_RE = re.compile(r"^\s*(?P<line>\d+):\s*(?P<code>DOC\d+):\s*(?P<msg>.*)$")


def _pydoclint_parse(stdout: str) -> list[dict[str, Any]]:
    """解析 pydoclint 输出：文件名单独成行、其后缩进的 `行号: DOCxxx: 消息` 属该文件。"""
    cur = ""
    out: list[dict[str, Any]] = []
    for raw in _strip_ansi(stdout).splitlines():
        s = raw.rstrip()
        if not s.strip():
            continue
        m = _PYDOCLINT_RE.match(s)
        if m:
            if cur:
                out.append({"file": cur, "line": int(m.group("line")),
                            "code": m.group("code"),
                            "message": m.group("msg").strip()})
            continue
        cand = s.strip()
        if cand.endswith(".py"):
            cur = _rel(cand)
    return out


def _dedup_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按 (file, line, code, message) 去重（保持原顺序）。

    pydoclint 会把同一批结果同时写到 stdout 与 stderr，合并两流后必须去重，
    否则每条违规被计两次。
    """
    seen: set = set()
    out: list[dict[str, Any]] = []
    for r in records:
        key = (r.get("file"), r.get("line"), r.get("code"), r.get("message"))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def run_pydoclint(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pydoclint：docstring 与函数签名一致性（Args/Returns/Raises 是否与真实签名相符）。

    与 darglint2 同维度但实现更新、更快；用 google 风格（本项目主流）。默认关闭
    「类型注解必须在签名/文档串里」两项（会放大噪音），只留结构性不一致（DOC1xx/2xx）。
    """
    exe = _script_exe("pydoclint")
    if not exe:
        return {"tool": "pydoclint", "available": False,
                "error": "pydoclint 可执行文件未找到"}
    dc = _tool_cfg(cfg, "pydoclint")
    exclude = set(dc.get("exclude", []))
    paths = [t for t in targets if t not in exclude] or list(targets)
    cmd = [exe, "--quiet", "--style=" + str(dc.get("style", "google")),
           "--arg-type-hints-in-signature=" + _bool_str(
               dc.get("arg_type_hints_in_signature", False)),
           "--arg-type-hints-in-docstring=" + _bool_str(
               dc.get("arg_type_hints_in_docstring", False)),
           "--skip-checking-short-docstrings=" + _bool_str(
               dc.get("skip_checking_short_docstrings", False)),
           *paths]
    proc = _run(cmd, timeout=int(dc.get("timeout", 1200)))
    # pydoclint 把「文件名 + 违规行」写到 stderr，且同一批结果在 stdout/stderr 各有一份，
    # 故合并两流后去重。
    blob = (proc.stdout or "") + "\n" + (proc.stderr or "")
    records = _dedup_records(_pydoclint_parse(blob))
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "pydoclint", "available": False, "error": bad}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    for rec in records:
        by_code[rec["code"]] += 1
        counts[f"pydoclint|{rec['file']}|{rec['code']}"] += 1
    return _finalize("pydoclint", records, by_code, counts, cfg["scan"]["max_items"])


def run_ty(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """ty（Astral）：极速类型检查器，会检查「无注解函数体」（mypy 默认跳过）——补最大盲区。"""
    exe = _script_exe("ty")
    if not exe:
        return {"tool": "ty", "available": False,
                "error": "ty 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    c = _tool_cfg(cfg, "ty")
    cmd = [exe, "check", "--output-format", "gitlab", "--no-progress",
           "--color", "never", "--python", _python_exe(), *targets]
    proc = _run(cmd, timeout=int(c.get("timeout", 900)))
    raw = _first_json(proc.stdout or "", "[]")
    try:
        items = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "ty", "available": False,
                "error": bad or f"ty JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for it in items if isinstance(items, list) else []:
        code = it.get("check_name") or "?"
        loc = it.get("location") or {}
        fpath = _rel(loc.get("path", ""))
        begin = ((loc.get("positions") or {}).get("begin") or {})
        by_code[code] += 1
        counts[f"ty|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": begin.get("line") or 0, "code": code,
                        "severity": it.get("severity", ""),
                        "message": (it.get("description") or "").replace("\n", " ").strip()})
    return _finalize("ty", records, by_code, counts, cfg["scan"]["max_items"])


def run_pyrefly(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pyrefly（Facebook）：内置 Pydantic/Django 支持的类型检查器，独立推理引擎交叉验证。"""
    exe = _script_exe("pyrefly")
    if not exe:
        return {"tool": "pyrefly", "available": False,
                "error": "pyrefly 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    c = _tool_cfg(cfg, "pyrefly")
    cmd = [exe, "check", "--output-format", "json", "--summary=none",
           "--python-interpreter-path", _python_exe(), *targets]
    proc = _run(cmd, timeout=int(c.get("timeout", 900)))
    raw = _first_json(proc.stdout or "", "{}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = _looks_unavailable(proc)
        return {"tool": "pyrefly", "available": False,
                "error": bad or f"pyrefly JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    errors = data.get("errors") if isinstance(data, dict) else data
    if not isinstance(errors, list):
        errors = []
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for e in errors:
        code = e.get("name") or "?"
        fpath = _rel(e.get("path", ""))
        by_code[code] += 1
        counts[f"pyrefly|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": e.get("line") or 0, "code": code,
                        "severity": e.get("severity", ""),
                        "message": (e.get("concise_description") or e.get("description") or "")
                                   .replace("\n", " ").strip()})
    return _finalize("pyrefly", records, by_code, counts, cfg["scan"]["max_items"])


def _iter_config_files(targets: list[str], extensions: list[str],
                       exclude: list[str]) -> list[Path]:
    """收集扫描目标内的 JSON/YAML 配置文件（供 check-jsonschema 校验）。"""
    exts = {e.lower() for e in extensions}
    found: list[Path] = []
    for tgt in targets:
        base = PROJECT_ROOT / tgt
        if base.is_file():
            if base.suffix.lower() in exts:
                found.append(base)
            continue
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in exts:
                continue
            rel = _rel(str(p))
            if any(x and x in rel for x in exclude):
                continue
            found.append(p)
    return sorted(set(found))


def run_validate_pyproject(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """validate-pyproject：按 PEP 621/518 规范校验 pyproject.toml（打包配置卫生，纯离线）。"""
    exe = _script_exe("validate-pyproject")
    if not exe:
        return {"tool": "validate-pyproject", "available": False,
                "error": "validate-pyproject 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    c = _tool_cfg(cfg, "validate_pyproject")
    files = [f for f in c.get("files", ["pyproject.toml"]) if (PROJECT_ROOT / f).exists()]
    if not files:
        return _skip_result("validate-pyproject", "未发现 pyproject.toml")
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for f in files:
        proc = _run([exe, str(PROJECT_ROOT / f)], timeout=int(c.get("timeout", 300)))
        blob = _strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or ""))
        if proc.returncode == 0 and "Valid file" in blob:
            continue
        bad = _looks_unavailable(proc)
        if bad and "Valid file" not in blob and not blob.strip():
            return {"tool": "validate-pyproject", "available": False, "error": bad}
        msg = " ".join(blob.split()) or "pyproject.toml 校验失败"
        by_code["invalid"] += 1
        counts[f"validate-pyproject|{f}|invalid"] += 1
        records.append({"file": f, "line": 0, "code": "invalid", "message": msg[-400:]})
    return _finalize("validate-pyproject", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=len(files))


def run_check_jsonschema(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """check-jsonschema：校验项目内 JSON/YAML 配置。

    每个文件优先用 `<schemas_dir>/<文件名>.schema.json`；无专用 schema 时退回内置「宽松
    schema」仅做语法/可解析性校验（防止配置文件损坏）。纯离线，不联网拉取远端 schema。
    """
    exe = _script_exe("check-jsonschema")
    if not exe:
        return {"tool": "check-jsonschema", "available": False,
                "error": "check-jsonschema 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    c = _tool_cfg(cfg, "check-jsonschema")
    files = _iter_config_files(targets, c.get("extensions", [".json", ".yaml", ".yml"]),
                               c.get("exclude", []))
    if not files:
        return _skip_result("check-jsonschema", "未发现 JSON/YAML 配置文件")
    schemas_dir = PROJECT_ROOT / c.get("schemas_dir", "tools/schemas")
    fallback = PROJECT_ROOT / c.get("fallback_schema", "")
    timeout = int(c.get("timeout", 300))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    checked = 0
    for p in files:
        specific = schemas_dir / f"{p.stem}.schema.json"
        use = specific if specific.exists() else (fallback if fallback.exists() else None)
        if use is None:
            continue
        try:
            proc = _run([exe, "--schemafile", str(use), str(p)], timeout=timeout)
        except subprocess.TimeoutExpired:
            continue
        checked += 1
        if proc.returncode == 0:
            continue
        blob = _strip_ansi((proc.stderr or "") + "\n" + (proc.stdout or ""))
        code = "schema" if specific.exists() else "syntax"
        by_code[code] += 1
        counts[f"check-jsonschema|{_rel(str(p))}|{code}"] += 1
        records.append({"file": _rel(str(p)), "line": 0, "code": code,
                        "message": (" ".join(blob.split()) or "校验失败")[-400:]})
    return _finalize("check-jsonschema", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=checked)


# ---------------------------------------------------------------------------
# 第六批工具：wemake-python-styleguide（flake8 插件）/ yamllint
# ---------------------------------------------------------------------------
_WPS_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<code>WPS\d+) (?P<msg>.*)$")


def _collect_wemake_records(stdout: str, per_file: int,
                            by_code: Counter, counts: Counter) -> list[dict[str, Any]]:
    """解析 wemake(flake8) 输出行，按单文件上限收集记录（防单文件淹没报告）。"""
    records: list[dict[str, Any]] = []
    seen_per_file: Counter = Counter()
    for raw in _strip_ansi(stdout or "").splitlines():
        m = _WPS_RE.match(raw.strip())
        if not m:
            continue
        fpath = _rel(m.group("file"))
        if seen_per_file[fpath] >= per_file:
            continue
        seen_per_file[fpath] += 1
        code = m.group("code")
        by_code[code] += 1
        counts[f"wemake|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg").strip()})
    return records


def run_wemake(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """wemake-python-styleguide：flake8 插件族（WPS 规则），严格风格/复杂度/一致性约束。

    以 flake8 为宿主，`--isolated` 忽略外部 flake8 配置（口径只由本扫描器决定），
    `--select=WPS` 只保留 WPS 规则码（E/F/W 等已由 ruff 覆盖，解析层再兜底过滤）。
    WPS 规则量大，用 max_per_file 限制单文件条目数，防止个别文件淹没报告。
    """
    exe = _script_exe("wemake")
    if not exe:
        return {"tool": "wemake", "available": False, "error": "flake8 可执行文件未找到"}
    wc = _tool_cfg(cfg, "wemake")
    exclude = set(wc.get("exclude", []))
    paths = [t for t in targets if t not in exclude] or list(targets)
    cmd = [exe, "--isolated", "--select=WPS",
           f"--max-line-length={int(wc.get('max_line_length', 120))}",
           "--format=default", *paths]
    proc = _run(cmd, timeout=int(wc.get("timeout", 1800)))
    per_file = int(wc.get("max_per_file", 200))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records = _collect_wemake_records(proc.stdout, per_file, by_code, counts)
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "wemake", "available": False, "error": bad}
    return _finalize("wemake", records, by_code, counts, cfg["scan"]["max_items"],
                     truncated_per_file=per_file)


_YAMLLINT_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): "
    r"\[(?P<level>\w+)\] (?P<msg>.*?)(?: \((?P<rule>[\w-]+)\))?$")


def run_yamllint(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """yamllint：YAML 配置文件规范检查（缩进/行宽/文档起始/重复键等）。

    与 check-jsonschema 互补：后者校验「结构是否符合 schema」，本工具校验「书写是否规范」。
    纯离线，按项目内 .yaml/.yml 逐文件解析 `parsable` 输出。
    """
    exe = _script_exe("yamllint")
    if not exe:
        return {"tool": "yamllint", "available": False,
                "error": "yamllint 可执行文件未找到"}
    yc = _tool_cfg(cfg, "yamllint")
    files = _iter_config_files(targets, [".yaml", ".yml"], yc.get("exclude", []))
    if not files:
        return _skip_result("yamllint", "未发现 YAML 配置文件")
    cmd = [exe, "-f", "parsable",
           f"--max-line-length={int(yc.get('max_line_length', 120))}",
           *[str(p) for p in files]]
    proc = _run(cmd, timeout=int(yc.get("timeout", 300)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for raw in _strip_ansi(proc.stdout or "").splitlines():
        m = _YAMLLINT_RE.match(raw.strip())
        if not m:
            continue
        code = m.group("rule") or "yaml"
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"yamllint|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg").strip()})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "yamllint", "available": False, "error": bad}
    return _finalize("yamllint", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=len(files))


_DOCFORMATTER_BEFORE_RE = re.compile(r"^---\s+before/(?P<file>.+?)\s*$")
_DIFF_HUNK_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(?P<line>\d+)")
_RSTCHECK_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):\s*\((?P<level>[A-Za-z]+)/\d+\)\s*(?P<msg>.*)$")


def run_docformatter(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """docformatter：按 PEP 257 规范化文档字符串（纯离线）。

    与 pydocstyle（判「是否合规」）、pydoclint（判「与签名是否一致」）互补——本工具
    回答「格式该怎么改」。以 `--check --diff` 只读运行（绝不改文件），解析 unified diff
    的 `--- before/<file>` 与 `@@ -a,b +c,d @@` 头，得到「文件:行」级定位。
    """
    exe = _script_exe("docformatter")
    if not exe:
        return {"tool": "docformatter", "available": False,
                "error": "docformatter 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    dc = _tool_cfg(cfg, "docformatter")
    exclude = set(dc.get("exclude", []))
    max_per_file = int(dc.get("max_per_file", 50))
    timeout = int(dc.get("timeout", 600))
    files = _iter_py_files(targets, exclude)
    if not files:
        return _skip_result("docformatter", "未发现 .py 文件")
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    chunk = 120  # 分批调用，避免 Windows 命令行长度上限
    for i in range(0, len(files), chunk):
        batch = [str(p) for p in files[i:i + chunk]]
        cmd = [exe, "--check", "--diff",
               "--wrap-summaries", str(int(dc.get("wrap_summaries", 120))),
               "--wrap-descriptions", str(int(dc.get("wrap_descriptions", 120))),
               *batch]
        proc = _run(cmd, timeout=timeout)
        out = _strip_ansi(proc.stdout or "")
        if not out.strip():
            bad = _looks_unavailable(proc)
            if bad:
                return {"tool": "docformatter", "available": False, "error": bad}
            continue
        cur: str | None = None
        seen: Counter = Counter()
        for line in out.splitlines():
            mb = _DOCFORMATTER_BEFORE_RE.match(line.strip())
            if mb:
                cur = _rel(mb.group("file"))
                continue
            mh = _DIFF_HUNK_RE.match(line.strip())
            if not mh or not cur:
                continue
            seen[cur] += 1
            if seen[cur] > max_per_file:
                continue
            by_code["docstring-format"] += 1
            counts[f"docformatter|{cur}|docstring-format"] += 1
            records.append({"file": cur, "line": int(mh.group("line")),
                            "code": "docstring-format",
                            "message": "文档字符串格式待规范化（摘要行句号/首行空行/换行宽度，可自动修复）"})
    return _finalize("docformatter", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=len(files))


def run_rstcheck(cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """rstcheck：reStructuredText 语法/引用校验（纯离线）。

    补 pymarkdown（Markdown）之外的 RST 维度。按 `<file>:<line>: (LEVEL/n) message`
    解析（rstcheck 6.x 输出，可能落在 stdout 或 stderr，两处都收）。
    """
    exe = _script_exe("rstcheck")
    if not exe:
        return {"tool": "rstcheck", "available": False,
                "error": "rstcheck 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    rc = _tool_cfg(cfg, "rstcheck")
    rst_targets = rc.get("targets") or targets
    files = _iter_config_files(rst_targets, rc.get("extensions", [".rst"]),
                               rc.get("exclude", []))
    if not files:
        return _skip_result("rstcheck", "未发现 RST 文件")
    cmd = [exe, "--report-level", str(rc.get("report_level", "WARNING")),
           *[str(p) for p in files]]
    proc = _run(cmd, timeout=int(rc.get("timeout", 600)))
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    blob = _strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or ""))
    for raw in blob.splitlines():
        m = _RSTCHECK_RE.match(raw.strip())
        if not m:
            continue
        code = (m.group("level") or "rst").upper()
        fpath = _rel(m.group("file"))
        by_code[code] += 1
        counts[f"rstcheck|{fpath}|{code}"] += 1
        records.append({"file": fpath, "line": int(m.group("line")), "code": code,
                        "message": m.group("msg").strip()})
    if not records:
        bad = _looks_unavailable(proc)
        if bad:
            return {"tool": "rstcheck", "available": False, "error": bad}
    return _finalize("rstcheck", records, by_code, counts, cfg["scan"]["max_items"],
                     files_scanned=len(files))


RUNNERS: dict[str, Callable[[dict[str, Any], list[str]], dict[str, Any]]] = {
    "ruff": run_ruff,
    "vulture": run_vulture,
    "radon": run_radon,
    "xenon": run_xenon,
    "complexipy": run_complexipy,
    "tryceratops": run_tryceratops,
    "refurb": run_refurb,
    "deadcode": run_deadcode,
    "pylint": run_pylint,
    "bandit": run_bandit,
    "mypy": run_mypy,
    "pyright": run_pyright,
    "basedpyright": run_basedpyright,
    "ty": run_ty,
    "pyrefly": run_pyrefly,
    "codespell": run_codespell,
    "interrogate": run_interrogate,
    "pydocstyle": run_pydocstyle,
    "darglint2": run_darglint2,
    "pymarkdown": run_pymarkdown,
    "pydoclint": run_pydoclint,
    "docformatter": run_docformatter,
    "rstcheck": run_rstcheck,
    "deptry": run_deptry,
    "pipdeptree": run_pipdeptree,
    "pip-licenses": run_pip_licenses,
    "validate-pyproject": run_validate_pyproject,
    "check-jsonschema": run_check_jsonschema,
    "pip-audit": run_pip_audit,
    "semgrep": run_semgrep,
    "detect-secrets": run_detect_secrets,
    "import-linter": run_import_linter,
    "vermin": run_vermin,
    "lizard": run_lizard,
    "pygount": run_pygount,
    "dlint": run_dlint,
    "pycycle": run_pycycle,
    "pydeps": run_pydeps,
    "importtime": run_importtime,
    "eradicate": run_eradicate,
    "cohesion": run_cohesion,
    "wemake": run_wemake,
    "yamllint": run_yamllint,
}


# ---------------------------------------------------------------------------
# 工具选择
# ---------------------------------------------------------------------------
def resolve_tools(cfg: dict[str, Any], groups: list[str] | None,
                  baseline_mode: bool) -> list[str]:
    """决定本次跑哪些工具。

    - 显式 --groups：按分组精确选择；
    - baseline_mode（--baseline-check / --update-baseline）：只跑 [scan].gate_tools，
      保证棘轮零点与回归总闸口径一致、且总闸不被重型工具拖慢；
    - 其余：全部分组（受各工具 enabled 约束）。
    """
    enabled = [t for t in TOOL_ORDER if _tool_cfg(cfg, t).get("enabled", True)]
    if groups:
        return [t for t in enabled if TOOL_GROUP[t] in groups]
    if baseline_mode:
        gate = set(cfg["scan"].get("gate_tools", []))
        return [t for t in enabled if t in gate]
    return list(enabled)


# ---------------------------------------------------------------------------
# 报告渲染
# ---------------------------------------------------------------------------
def _summary_counts(tools: dict[str, Any]) -> dict[str, int]:
    out: dict[str, int] = {}
    for name, t in tools.items():
        if not t or not t.get("available"):
            continue
        if name == "radon":
            out["radon_high_cc"] = t.get("high_complexity_count", 0)
        elif name == "coverage":
            out["coverage_percent"] = int(t.get("percent", 0))
        elif name == "interrogate":
            out["interrogate_percent"] = int(t.get("percent") or 0)
        else:
            out[name] = t.get("total", 0)
    return out


def _tool_status_line(name: str, t: dict[str, Any]) -> str:
    if not t or not t.get("available"):
        return f"不可用：{t.get('error') if t else '未执行'}"
    if t.get("skipped"):
        return f"跳过（{t.get('note', '未产出结果')}）"
    if name == "radon":
        return f"平均 {t.get('average_complexity')}，高复杂度块 {t.get('high_complexity_count')} 个"
    if name == "interrogate":
        return f"docstring 覆盖率 {t.get('percent')}%，缺失 {t.get('total')} 处"
    if name == "coverage":
        return f"{t.get('percent')}%（语句 {t.get('num_statements')}）"
    if name == "pip-licenses":
        return f"{t.get('total')} 项问题（共审计 {t.get('packages_scanned')} 个包）"
    top = "、".join(f"{c}:{n}" for c, n in list(t.get("by_code", {}).items())[:6])
    return f"{t.get('total')} 条   {top}"


def _render_radon_section(t: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if t.get("by_rank"):
        out += ["| 等级 | 块数 |", "| --- | --- |"]
        out += [f"| {rank} | {cnt} |" for rank, cnt in t["by_rank"].items()]
        out.append("")
    if t.get("worst"):
        out += [f"### 高复杂度块（rank ≥ {t.get('report_min_rank')}，最差 {len(t['worst'])} 个）", "",
                "| 文件:行 | 名称 | 复杂度 | 等级 |", "| --- | --- | --- | --- |"]
        out += [f"| `{b['file']}:{b['line']}` | {b['name']} | {b['complexity']} | {b['rank']} |"
                for b in t["worst"]]
        out.append("")
    if t.get("mi_worst"):
        out += ["### 可维护性最差文件（MI 越低越难维护）", "",
                "| 文件 | MI | 等级 |", "| --- | --- | --- |"]
        out += [f"| `{f['file']}` | {f['mi']} | {f['rank']} |" for f in t["mi_worst"]]
        out.append("")
    return out


def _render_tool_section(t: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if t.get("by_code"):
        out += ["| 规则码 | 数量 |", "| --- | --- |"]
        out += [f"| {code} | {cnt} |" for code, cnt in list(t["by_code"].items())[:30]]
        out.append("")
    if t.get("items"):
        out += ["<details><summary>明细（前 40 条，完整见 JSON）</summary>", ""]
        for it in t["items"][:40]:
            loc = f"{it['file']}:{it['line']}" if it.get("line") else str(it.get("file"))
            out.append(f"- `{loc}` [{it.get('code')}] {it.get('message', '')}")
        out += ["", "</details>", ""]
    return out


def _render_overview(report: dict[str, Any]) -> list[str]:
    tools = report["tools"]
    out: list[str] = ["## 一、概览", ""]
    for group in GROUP_ORDER:
        members = [t for t in report.get("tools_run", []) if TOOL_GROUP.get(t) == group]
        if not members:
            continue
        out += [f"### {GROUP_TITLES[group]}（{group}）", "", "| 工具 | 结果 |", "| --- | --- |"]
        out += [f"| {TOOL_TITLES.get(n, n)} | {_tool_status_line(n, tools.get(n) or {})} |"
                for n in members]
        out.append("")
    return out


def _render_regressions(regressions: list[dict[str, Any]]) -> list[str]:
    if not regressions:
        return []
    out: list[str] = ["## 二、基线棘轮：新增问题（需优先处理）", "",
                      "| 键（工具\\|文件\\|规则） | 基线 | 当前 |", "| --- | --- | --- |"]
    out += [f"| `{r['key']}` | {r['baseline']} | {r['current']} |" for r in regressions]
    out.append("")
    return out


def render_markdown(report: dict[str, Any], regressions: list[dict[str, Any]],
                    initialized: bool) -> str:
    tools = report["tools"]
    lines: list[str] = []
    lines.append("# 筱溪代码质量扫描报告")
    lines.append("")
    lines.append(f"- 生成时间：{report['generated_at']}")
    lines.append(f"- 扫描目标：{', '.join(report['targets'])}")
    lines.append(f"- 运行分组：{', '.join(report.get('groups_run', [])) or '无'}")
    lines.append(f"- 运行工具：{', '.join(report.get('tools_run', [])) or '无'}")
    if initialized:
        lines.append("- 基线：**首次运行，已初始化基线**（本次不判红）")
    lines.append("")

    lines.extend(_render_overview(report))
    lines.extend(_render_regressions(regressions))

    # 分工具明细
    section = 3
    for name in report.get("tools_run", []):
        t = tools.get(name) or {}
        if not t.get("available") or t.get("skipped"):
            continue
        lines.append(f"## {section}、{TOOL_TITLES.get(name, name)}（{t.get('total', 'N/A')} 条）")
        lines.append("")
        lines.extend(_render_radon_section(t) if name == "radon" else _render_tool_section(t))
        section += 1

    lines.append("## 交接说明")
    lines.append("")
    lines.append("把本报告（或 `code_quality_report.json`）交给 AI，即可按 `文件:行` 直接定位修复。")
    lines.append("每个工具执行后已把阶段产物写入 `code_fix_report/tools/<工具>.json`（含逐条 `文件:行`），")
    lines.append("AI 可逐工具读取→修复→复扫该工具，形成「导出→修复→复扫」闭环。")
    lines.append("修复后重跑本扫描器，新增问题清零即为达标；`--update-baseline` 可重置棘轮零点。")
    lines.append("")
    return "\n".join(lines)


def print_console_summary(report: dict[str, Any], regressions: list[dict[str, Any]],
                          initialized: bool, report_dir: Path) -> None:
    tools = report["tools"]
    print("=== 代码质量扫描 ===")
    for group in GROUP_ORDER:
        members = [t for t in report.get("tools_run", []) if TOOL_GROUP.get(t) == group]
        if not members:
            continue
        print(f"[{GROUP_TITLES[group]}]")
        for name in members:
            print(f"  {name:<14} {_tool_status_line(name, tools.get(name) or {})}")
    if initialized:
        print("  基线：首次运行，已初始化（本次不判红）")
    if regressions:
        print(f"  !! 基线棘轮：发现 {len(regressions)} 处新增问题")
        for r in regressions[:20]:
            print(f"     {r['key']}  基线 {r['baseline']} → 当前 {r['current']}")
    print(f"  报告：{report_dir / 'code_quality_report.md'}")


def print_groups() -> None:
    print("=== 扫描分组与工具 ===")
    for group in GROUP_ORDER:
        members = [t for t in TOOL_ORDER if TOOL_GROUP[t] == group]
        print(f"  {group:<12} {GROUP_TITLES[group]:<6} {'、'.join(members)}")
    print("")
    print("用法：--groups static security   （空格分隔；缺省=全部分组）")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def _ratchet_counts(tools: dict[str, Any]) -> dict[str, int]:
    merged: Counter = Counter()
    for t in tools.values():
        if t and t.get("available") and t.get("ratchet_counts"):
            merged.update(t["ratchet_counts"])
    return dict(merged)


def _parse_scan_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="筱溪代码质量扫描器")
    parser.add_argument("--update-baseline", action="store_true", help="把当前问题写为基线（棘轮零点）")
    parser.add_argument("--baseline-check", action="store_true", help="只拦新增问题（回归总闸调用）")
    parser.add_argument("--with-coverage", action="store_true", help="附加 pytest 覆盖率（较慢/发热）")
    parser.add_argument("--groups", nargs="*", default=None,
                        help="只跑指定分组（static/security/type/docs/deps/architecture）")
    parser.add_argument("--list-groups", action="store_true", help="列出分组与工具后退出")
    parser.add_argument("--targets", nargs="*", default=None, help="覆盖扫描目标")
    parser.add_argument("--quiet", action="store_true", help="不打印控制台摘要")
    return parser.parse_args(argv)


def _reject_unknown_groups(groups: list[str] | None) -> bool:
    if not groups:
        return False
    unknown = [g for g in groups if g not in GROUP_ORDER]
    if unknown:
        print(f"[参数错误] 未知分组：{', '.join(unknown)}（可用：{', '.join(GROUP_ORDER)}）")
        return True
    return False


def _run_scan_pass(cfg: dict[str, Any], targets: list[str], tools_run: list[str],
                   tools_dir: Path, quiet: bool, with_coverage: bool,
                   ) -> tuple[dict[str, Any], list[str]]:
    tools: dict[str, Any] = {}
    for name in tools_run:
        t0 = time.perf_counter()
        try:
            result = RUNNERS[name](cfg, targets)
        except subprocess.TimeoutExpired as exc:
            result = _skip_result(name, f"执行超时（{exc.timeout}s），已跳过")
        except Exception as exc:  # noqa: BLE001 - 单工具异常不得中断整体扫描
            result = _skip_result(name, f"执行异常已跳过：{type(exc).__name__}: {exc}")
        if not isinstance(result, dict):
            result = _skip_result(name, "执行器返回非字典结果，已跳过")
        result.setdefault("tool", name)
        result["duration_seconds"] = round(time.perf_counter() - t0, 2)
        tools[name] = result
        _dump_tool_artifact(tools_dir, name, result)
        if not quiet:
            print(f"  [{name}] {_tool_status_line(name, result)}  （{result['duration_seconds']}s）")
    return tools, _run_coverage_pass(cfg, tools, tools_run, tools_dir,
                                     with_coverage or bool(cfg["coverage"].get("enabled")))


def _run_coverage_pass(cfg: dict[str, Any], tools: dict[str, Any], tools_run: list[str],
                       tools_dir: Path, enabled: bool) -> list[str]:
    if not enabled:
        return tools_run
    t0 = time.perf_counter()
    try:
        tools["coverage"] = run_coverage(cfg)
    except Exception as exc:  # noqa: BLE001
        tools["coverage"] = _skip_result("coverage", f"执行异常已跳过：{exc}")
    tools["coverage"].setdefault("tool", "coverage")
    tools["coverage"]["duration_seconds"] = round(time.perf_counter() - t0, 2)
    if "coverage" not in tools_run:
        tools_run = [*tools_run, "coverage"]
    _dump_tool_artifact(tools_dir, "coverage", tools["coverage"])
    return tools_run


def _build_report_dict(targets: list[str], tools_run: list[str], tools: dict[str, Any],
                       start: float, tools_dir: Path) -> dict[str, Any]:
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "duration_seconds": round(time.perf_counter() - start, 2),
        "targets": targets,
        "groups_run": [g for g in GROUP_ORDER
                       if any(TOOL_GROUP.get(t) == g for t in tools_run)],
        "tools_run": tools_run,
        "summary": _summary_counts(tools),
        "artifacts": {
            "tools_dir": _rel(str(tools_dir)),
            "per_tool": {n: _rel(str(tools_dir / f"{n}.json")) for n in tools_run},
        },
        "tools": tools,
    }


def _merge_gate_baseline(baseline_path: Path, tools_run: list[str],
                         current: dict[str, int]) -> None:
    # 未指定分组时，--update-baseline 只重置 gate 工具零点：保留基线中其他工具的既有
    # 零点，避免"顺手"把非闸工具的当前值写死（那会掩盖其后续退化）。
    try:
        existing = json.loads(baseline_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        existing = {}
    gate_prefix = tuple(f"{t}|" for t in tools_run)
    merged = {k: v for k, v in existing.items() if not k.startswith(gate_prefix)}
    merged.update(current)
    baseline_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2, sort_keys=True),
                             encoding="utf-8")


def _apply_baseline(args: argparse.Namespace, baseline_mode: bool, tools_run: list[str],
                    current: dict[str, int],
                    baseline_path: Path) -> tuple[list[dict[str, Any]], bool]:
    if args.update_baseline:
        if baseline_mode and not args.groups and baseline_path.exists():
            _merge_gate_baseline(baseline_path, tools_run, current)
        else:
            baseline_path.write_text(json.dumps(current, ensure_ascii=False, indent=2, sort_keys=True),
                                     encoding="utf-8")
        return [], False
    if not args.baseline_check:
        return [], False
    if not baseline_path.exists():
        baseline_path.write_text(json.dumps(current, ensure_ascii=False, indent=2, sort_keys=True),
                                 encoding="utf-8")
        return [], True
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    regressions: list[dict[str, Any]] = []
    for key, cnt in current.items():
        base = baseline.get(key, 0)
        if cnt > base:
            regressions.append({"key": key, "baseline": base, "current": cnt})
    return regressions, False


def _missing_gate_failure(cfg: dict[str, Any], tools: dict[str, Any]) -> bool:
    missing = [name for name, t in tools.items() if t and t.get("available") is False]
    if missing:
        print(f"[环境失败] 工具不可用：{', '.join(missing)}（请检查 .runtime 依赖安装）")
        gate = set(cfg["scan"].get("gate_tools", []))
        # 单步容错：非闸门工具不可用只标注、不判环境失败；闸门工具缺失才 exit 2（保证总闸安全）。
        if any(m in gate for m in missing):
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    args = _parse_scan_args(argv)

    if args.list_groups:
        print_groups()
        return 0

    cfg = load_config()
    targets: list[str] = args.targets or cfg["scan"]["targets"]
    report_dir = PROJECT_ROOT / cfg["scan"]["report_dir"]
    report_dir.mkdir(parents=True, exist_ok=True)

    if _reject_unknown_groups(args.groups):
        return 2

    baseline_mode = bool(args.baseline_check or args.update_baseline)
    tools_run = resolve_tools(cfg, args.groups, baseline_mode)
    if not tools_run:
        print("[参数错误] 未选中任何工具（检查 --groups 与各工具 enabled 配置）")
        return 2

    start = time.perf_counter()
    tools_dir = report_dir / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)
    tools, tools_run = _run_scan_pass(cfg, targets, tools_run, tools_dir,
                                     args.quiet, args.with_coverage)

    report = _build_report_dict(targets, tools_run, tools, start, tools_dir)

    current = _ratchet_counts(tools)
    baseline_path = report_dir / "code_quality_baseline.json"
    regressions, initialized = _apply_baseline(args, baseline_mode, tools_run,
                                               current, baseline_path)

    (report_dir / "code_quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (report_dir / "code_quality_report.md").write_text(
        render_markdown(report, regressions, initialized), encoding="utf-8")

    if not args.quiet:
        print_console_summary(report, regressions, initialized, report_dir)

    if _missing_gate_failure(cfg, tools):
        return 2

    if args.baseline_check and regressions:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
