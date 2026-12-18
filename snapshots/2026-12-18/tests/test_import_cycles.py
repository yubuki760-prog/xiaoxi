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


def test_no_cycle_topic_manager_topic_json_backend() -> None:
    """循环⑤：topic_manager ↔ topic_json_backend 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "topic_manager", "topic_json_backend"), (
        "topic_manager ↔ topic_json_backend 仍存在静态 import 循环："
        f"tm→{sorted(graph.get('topic_manager', ()))} "
        f"b→{sorted(graph.get('topic_json_backend', ()))}"
    )


def test_no_cycle_quality_scoring_rules_dimension_aliases() -> None:
    """循环⑥：quality_scoring_rules ↔ quality_dimension_aliases 必须已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "quality_scoring_rules", "quality_dimension_aliases"), (
        "quality_scoring_rules ↔ quality_dimension_aliases 仍存在静态 import 循环："
        f"qsr→{sorted(graph.get('quality_scoring_rules', ()))} "
        f"qda→{sorted(graph.get('quality_dimension_aliases', ()))}"
    )


def test_no_cycle_bookrun_commit_chain() -> None:
    """GI-20261214-201826-6846a9：BookRun 提交主链 8 模块互不构成 import 环（SCC3）。

    修复前实测 8 节点强连通 = RED。脱环方向：抽出单向叶子 core/rewrite_budget_policy.py、
    路径解析下沉 core/project_layout、私有谓词下沉单向侧；服务反向边改经 sys.modules
    观察（保留 monkeypatch 契约，不改测试）。
    """
    from itertools import combinations

    graph = build_import_graph()
    chain = (
        "ai_controller_helpers",
        "arc_chapter_rewrite",
        "arc_rejected_commit_support",
        "book_run_adapter",
        "chapter_accepted_effects",
        "chapter_application_service",
        "chapter_commit_preparation",
        "chapter_quality_gateway",
    )
    for a, b in combinations(chain, 2):
        assert not in_same_cycle(graph, a, b), (
            f"BookRun 主链 SCC 未脱开: {a} <-> {b} "
            f"{a}→{sorted(graph.get(a, ()))} {b}→{sorted(graph.get(b, ()))}"
        )


def test_no_cycle_chapter_state_store_recovery_service() -> None:
    """GI-20261210-235705-c912a3：chapter_state_store ↔ chapter_state_recovery_service 已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "chapter_state_store", "chapter_state_recovery_service"), (
        "chapter_state_store ↔ chapter_state_recovery_service 仍存在静态 import 循环："
        f"store→{sorted(graph.get('chapter_state_store', ()))} "
        f"svc→{sorted(graph.get('chapter_state_recovery_service', ()))}"
    )


def test_no_cycle_foreshadowing_models_triple() -> None:
    """GI-20261210-235705-c912a3：foreshadowing 三元组互不构成 import 环。"""
    from itertools import combinations

    graph = build_import_graph()
    triple = ("foreshadowing_chain_model", "foreshadowing_model_support", "foreshadowing_models")
    for a, b in combinations(triple, 2):
        assert not in_same_cycle(graph, a, b), (
            f"foreshadowing SCC 未脱开: {a} <-> {b} "
            f"{a}→{sorted(graph.get(a, ()))} {b}→{sorted(graph.get(b, ()))}"
        )


def test_no_cycle_narrative_phase_linkage_engine() -> None:
    """GI-20261210-235705-c912a3：narrative_phase_linkage ↔ narrative_structure_engine 已脱环。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "narrative_phase_linkage", "narrative_structure_engine"), (
        "narrative_phase_linkage ↔ narrative_structure_engine 仍存在静态 import 循环："
        f"linkage→{sorted(graph.get('narrative_phase_linkage', ()))} "
        f"engine→{sorted(graph.get('narrative_structure_engine', ()))}"
    )
