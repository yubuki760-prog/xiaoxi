"""core/ 静态 import 循环回归测试（回归资产契约 R3 真实断言）。

背景：`code_fix_report/tools/pydeps.json` 曾报 core/ 存在 4 处历史 import 循环，
运行时靠函数内延迟 import 不炸，但静态分析判环（架构债）。
本测试用 AST 重建 core/ 静态 import 图（含函数体内延迟 import，与 pydeps 同口径），
以「互达可达性（同强连通分量）」判定环，逐对断言目标模块对已脱环。
"""

from __future__ import annotations

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[1] / "core"


def build_import_graph() -> dict[str, set[str]]:
    """构建 core/ 静态 import 有向图（含嵌套作用域内的延迟 import）。"""
    graph: dict[str, set[str]] = {}
    for py in sorted(CORE_DIR.glob("*.py")):
        tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
        deps: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.level == 1 and node.module:
                    deps.add(node.module.split(".")[0])
                elif node.level == 0 and node.module and node.module.startswith("core."):
                    deps.add(node.module.split(".")[1])
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("core."):
                        deps.add(alias.name.split(".")[1])
        deps.discard(py.stem)
        graph[py.stem] = deps
    return graph


def reachable(graph: dict[str, set[str]], src: str, dst: str) -> bool:
    """判断静态 import 图中 src 是否可达 dst。"""
    seen: set[str] = set()
    stack = [src]
    while stack:
        cur = stack.pop()
        if cur == dst:
            return True
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(graph.get(cur, ()))
    return False


def in_same_cycle(graph: dict[str, set[str]], a: str, b: str) -> bool:
    """两模块互达 = 同一强连通分量 = 存在含二者的 import 环。"""
    return reachable(graph, a, b) and reachable(graph, b, a)


def test_no_cycle_authoritative_path_engine_path_utils() -> None:
    """循环①：authoritative_path_engine ↔ path_utils 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "authoritative_path_engine", "path_utils"), (
        "authoritative_path_engine ↔ path_utils 仍存在静态 import 循环："
        f"APE→{sorted(graph.get('authoritative_path_engine', ()))} "
        f"PU→{sorted(graph.get('path_utils', ()))}"
    )


def test_no_cycle_config_prompt_manager() -> None:
    """循环②：config ↔ prompt_manager 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "config", "prompt_manager"), (
        "config ↔ prompt_manager 仍存在静态 import 循环："
        f"config→{sorted(graph.get('config', ()))} "
        f"pm→{sorted(graph.get('prompt_manager', ()))}"
    )


def test_no_cycle_genre_narrative_paradigm_builtins() -> None:
    """循环③：genre_narrative_paradigm ↔ genre_paradigm_builtins 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "genre_narrative_paradigm", "genre_paradigm_builtins"), (
        "genre_narrative_paradigm ↔ genre_paradigm_builtins 仍存在静态 import 循环："
        f"gnp→{sorted(graph.get('genre_narrative_paradigm', ()))} "
        f"builtins→{sorted(graph.get('genre_paradigm_builtins', ()))}"
    )


def test_no_cycle_intent_analyzer_fewshot() -> None:
    """循环④：intent_analyzer ↔ intent_classifier_fewshot 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "intent_analyzer", "intent_classifier_fewshot"), (
        "intent_analyzer ↔ intent_classifier_fewshot 仍存在静态 import 循环："
        f"ia→{sorted(graph.get('intent_analyzer', ()))} "
        f"fewshot→{sorted(graph.get('intent_classifier_fewshot', ()))}"
    )


def test_no_cycle_outline_support_application_service() -> None:
    """大纲生成辅助实现不得让 controller support 与应用服务互相回导入。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "ai_controller_outline_support", "outline_application_service"), (
        "ai_controller_outline_support ↔ outline_application_service 仍存在静态 import 循环："
        f"support→{sorted(graph.get('ai_controller_outline_support', ()))} "
        f"service→{sorted(graph.get('outline_application_service', ()))}"
    )


def test_no_cycle_stock_scan_news_learning() -> None:
    """全 A 扫描 mixin 不得为回退抓取器反向导入新闻学习门面。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "stock_all_a_scan_mixin", "stock_news_learning"), (
        "stock_all_a_scan_mixin ↔ stock_news_learning 仍存在静态 import 循环："
        f"scan→{sorted(graph.get('stock_all_a_scan_mixin', ()))} "
        f"news→{sorted(graph.get('stock_news_learning', ()))}"
    )


def test_no_cycle_unified_outline_component() -> None:
    """统一大纲的 models/状态机/mixin 不得反向依赖组装流水线。"""
    modules = [
        "unified_outline_chapter_mixin",
        "unified_outline_compat_mixin",
        "unified_outline_crud_mixin",
        "unified_outline_generation_mixin",
        "unified_outline_governance_mixin",
        "unified_outline_models",
        "unified_outline_pipeline",
    ]
    graph = build_import_graph()
    cyclic_pairs = [
        (a, b)
        for index, a in enumerate(modules)
        for b in modules[index + 1 :]
        if in_same_cycle(graph, a, b)
    ]
    assert not cyclic_pairs, (
        "unified_outline 仍有模块处于同一循环分量："
        + "; ".join(f"{a} ↔ {b}" for a, b in cyclic_pairs)
    )
