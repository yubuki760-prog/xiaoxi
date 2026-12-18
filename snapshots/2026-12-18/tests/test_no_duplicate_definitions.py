# -*- coding: utf-8 -*-
"""同名同作用域重复定义护栏（断链家族 #5：追加式改写留下的被遮蔽死代码）。

病根：LLM 自修复 / 补丁路径曾把「改写后的方法」以「追加」而非「替换」的方式写进
类体尾部，导致同名方法在同一作用域出现两次——Python 按「后者覆盖前者」绑定，
前一份成为永不执行的死代码。行为侥幸正确，但后续针对第一份的维护修改会被静默吞掉
（改了等于没改），是典型的「无痕故障」。

2026-10-09 实况：
  - core/ai_controller_helpers.py：_should_generate_by_arc / _generate_chapters_by_arc /
    _post_chapter_success / _batch_finalize 各重复定义一次（前份为紧凑版死代码）。
  - core/gui.py：_refresh_rules_listbox 重复定义（后份带 GUI 生命周期 try/except，前份无）。

本护栏锁定：core/、plugins/、main.py 内任意作用域（模块 / 类 / 函数）不得出现同名重复绑定；
唯一合法例外是 property getter/setter/deleter 组（getter 与 setter 天然同名）
与 typing.overload 组（PEP 484：≥1 个 @overload 类型桩 + 恰好一个实现体，且实现体
必须是最后一份——桩在实现体之后会真遮蔽实现体，仍报红）。
"""
from __future__ import annotations

import ast
import warnings
from pathlib import Path
from typing import Iterator, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
SCAN_TARGETS = [ROOT / "core", ROOT / "plugins", ROOT / "main.py"]
# 旧版本核心代码备份目录（非生产路径，不纳入本护栏）
SKIP_DIR_PARTS = {"th2(旧版本核心代码！）"}


def _iter_py(target: Path) -> Iterator[Path]:
    if target.is_dir():
        for p in sorted(target.rglob("*.py")):
            if any(part in SKIP_DIR_PARTS for part in p.parts):
                continue
            yield p
    elif target.exists():
        yield target


def _is_overload_stub(node) -> bool:
    """判断是否 typing.overload 类型桩（@overload / @typing.overload / @t.overload）。"""
    for dec in getattr(node, "decorator_list", []) or []:
        text = ast.unparse(dec)
        if text == "overload" or text.endswith(".overload"):
            return True
    return False


def _scan_scope(body: List[ast.stmt], scope: str, path: Path,
                out: List[Tuple[str, str, str, List[int]]]) -> None:
    """递归检查单个作用域内的同名重复绑定，并下钻子作用域。"""
    seen: dict = {}
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            seen.setdefault(node.name, []).append(node)
    for name, defs in seen.items():
        if len(defs) <= 1:
            continue
        decos = {
            ast.unparse(d.decorator_list[0])
            for d in defs
            if getattr(d, "decorator_list", None)
        }
        is_property_group = bool(decos) and decos <= {
            "property", f"{name}.setter", f"{name}.deleter",
        }
        # typing.overload 组（PEP 484）：@overload 桩仅为静态类型声明，运行时由实现体
        # 覆盖是语言语义（非死代码遮蔽）。保留牙齿：恰好一个实现体且实现体必须是
        # 最后一份，桩在实现体之后会真遮蔽实现 = 仍报红。
        overload_stubs = [d for d in defs if _is_overload_stub(d)]
        impls = [d for d in defs if not _is_overload_stub(d)]
        is_overload_group = (
            len(overload_stubs) >= 1
            and len(impls) == 1
            and impls[0].lineno == max(d.lineno for d in defs)
        )
        if not (is_property_group or is_overload_group):
            out.append((str(path), scope, name, [d.lineno for d in defs]))
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            _scan_scope(node.body, f"{scope}.{node.name}", path, out)


def test_no_duplicate_definitions_in_production_code():
    violations: List[Tuple[str, str, str, List[int]]] = []
    for target in SCAN_TARGETS:
        for path in _iter_py(target):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    tree = ast.parse(path.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            _scan_scope(tree.body, "<module>", path, violations)
    assert not violations, (
        "同名同作用域重复定义（后者遮蔽前者，前者为永不执行的死代码）:\n"
        + "\n".join(f"  {p} :: {scope}.{name} @ lines {lines}"
                    for p, scope, name, lines in violations)
    )