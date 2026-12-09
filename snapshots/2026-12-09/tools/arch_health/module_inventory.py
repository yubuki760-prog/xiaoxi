#!/usr/bin/env python3
"""只读模块资产盘点器：生成全量模块、调用方、测试、动态入口与终局建议。

本工具不删除、不移动、不改写任何生产模块。静态零引用只进入复核队列，
绝不直接判定可归档；历史副本与生产扫描集合严格分离。
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ARCH_DIR = Path(__file__).resolve().parent
if str(ARCH_DIR) not in sys.path:
    sys.path.insert(0, str(ARCH_DIR))
from _dep_graph import build_graph  # noqa: E402,RUF100

PRODUCTION_DIRS = (
    "core", "launcher", "shared", "plugins", "macros", "packaging",
    "migrations", "tools",
)
HISTORY_DIR_PREFIXES = (
    "legacy_th71_work", "backup_gui_", "build_release", "build_clean_installer",
    "superseded_backups", "backup_files", "versions", "_probe_tmp",
    "smoke_project", "default_project",
)
EXCLUDED_PARTS = {
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".runtime",
    ".venv", ".git", ".trae", "node_modules", "test_output", "novel_projects",
}
REVIEW_VERDICTS = {
    "test_output_b1_apply_pqm.py": (
        "oneoff_root_script",
        "历史等价改造的一次性 apply/锚点脚本；不是生产入口，Task 17 按证据价值归档",
    ),
    "build_cython_core.py": (
        "build_tooling_entrypoint",
        "Cython 构建脚本，由打包流程/开发者显式执行；保留并在打包域登记",
    ),
    "core/cleanup_center.py": (
        "dynamic_discovery_candidate",
        "DECLARED_REAL_BUILDERS 按名称登记，但不在 AIController 实际 component_map；Task 17 核实是否仍有 UI/CLI 消费，未证实前保留",
    ),
    "core/native_engine_router.py": (
        "dynamic_discovery_candidate",
        "在 module_integrity 声明表与自升级目标中出现，未发现主链业务调用；Task 17 判定接线或归档",
    ),
    "core/native_engine.py": (
        "suspect_unintegrated",
        "仅发现保护/自升级/数据目录相关提及，未发现主链实例化；与 router/upgrade_optimizer 同域复核",
    ),
    "core/native_engine_upgrade_optimizer.py": (
        "suspect_unintegrated",
        "仅在文件分类/自我画像等元数据中出现，未发现真实业务消费者；Task 17 与 native_engine 簇统一裁决",
    ),
    "core/network_learning_health.py": (
        "candidate_archive_pending_full_text",
        "活跃生产 Python 中未发现外部标识符引用；Task 17 仍须查 JSON 配置/插件/入口后再归档",
    ),
    "core/startup_background_manager.py": (
        "suspect_unintegrated",
        "仅在功能完成中心/系统健康升级器的文件名清单中出现；需核实是否只有登记而无真实调用",
    ),
    "core/gui_plugin_panel.py": (
        "suspect_unintegrated",
        "仅 event_bus 注释和自身定义；GUI 未导入该面板。Task 17 核实插件 UI 是否被其他入口动态加载",
    ),
    "core/writing_capability_max_upgrader.py": (
        "suspect_unintegrated",
        "仅系统健康文件名清单和写作中枢的优先级字符串；未发现真实实例调用",
    ),
    "core/self_engine_upgrade_session.py": (
        "suspect_unintegrated",
        "仅文件分类/画像/artifact catalog 元数据；需核实自我升级流程是否动态发现",
    ),
    "core/llm_code_self_repair.py": (
        "protected_or_metadata_only",
        "受保护/分类/画像清单提及；先核实是否由 self-healing 动态调用，禁止直接归档",
    ),
    "core/generated_patch_manifest.py": (
        "generated_data_asset",
        "由 PatchCoreMaterializer 生成并被学习补丁接口按路径读取；不是普通死模块，禁止手改/误删",
    ),
    "core/except_pass_governance.py": (
        "quality_gate_entrypoint",
        "回归总闸以 python -m core.except_pass_governance 调用；保留",
    ),
    "core/stock_launcher.py": (
        "standalone_entrypoint",
        "build_stock_launcher.py 与安装器作为独立股票入口；保留",
    ),
    "macros/macro_recorder.py": (
        "duplicate_standalone_demo",
        "独立 Tk 演示脚本；GUI 实际使用 core/macro_recorder.py。Task 17 决定保留为示例或归档，不能替换/删除 core 实现",
    ),
    "migrations/migrate_permanent_rules_v2.py": (
        "migration_entrypoint",
        "一次性迁移 CLI；保留至版本兼容窗口结束，归档需记录迁移历史",
    ),
    "xiaoxi_public_installer.py": (
        "packaging_entrypoint",
        "build_clean_installer.py 显式引用；保留",
    ),
}
REVIEW_QUEUE_CLASSIFICATIONS = {
    "review_zero_reference", "test_only_or_indirect",
    "candidate_archive_pending_full_text", "suspect_unintegrated",
    "suspect_root_copy", "dynamic_discovery_candidate",
    "duplicate_standalone_demo", "oneoff_root_script",
    "protected_or_metadata_only",
}
PROTECTED_ASSETS = (
    {"path": "tests/", "protection": "受保护测试：不删、不移、不改名；新增须挂总闸并登记指纹"},
    {"path": "test_50w/", "protection": "受保护测试资产：不删、不移、不改名"},
    {"path": "AGENTS.md", "protection": "项目入口规则：禁止删除/移动/改名"},
    {"path": "superseded_backups/", "protection": "历史备份永久保留，禁止删除"},
    {"path": "test_output/fault_signatures.json", "protection": "故障签名只经 fault_draft --commit 修改"},
    {"path": "packaging/xiaoxi.spec", "protection": "打包入口：归档/移动模块前必须复核 hiddenimports"},
)
DOMAIN_PREFIXES = (
    ("stock_", "integrations.stock"),
    ("self_", "integrations.self_evolution"),
    ("evolution_", "integrations.self_evolution"),
    ("learning_", "integrations.learning"),
    ("llm_learning_", "integrations.learning"),
    ("news_learning_", "integrations.learning"),
    ("video_watching_", "integrations.learning"),
    ("chapter_", "application.chapters"),
    ("plot_", "domain.narrative.plot"),
    ("outline_", "application.outlines"),
    ("setting_", "domain.settings"),
    ("character_", "domain.characters"),
    ("world_", "domain.world"),
    ("quality_", "domain.quality"),
    ("reader_", "domain.reader_experience"),
    ("project_", "application.projects"),
    ("prompt_", "domain.prompts"),
    ("gui", "entry.gui"),
    ("plugin_", "platform.plugins"),
    ("event_", "platform.events"),
    ("state_", "platform.state"),
    ("unified_state_", "platform.state"),
    ("safe_", "platform.safety"),
    ("log", "platform.logging"),
    ("unified_logger", "platform.logging"),
    ("paths", "platform.paths"),
    ("path_utils", "platform.paths"),
    ("config", "platform.config"),
    ("json_utils", "platform.json"),
    ("atomic_write", "platform.storage"),
)


def _rel(path: Path, root: Path | None = None) -> str:
    return path.relative_to(root or ROOT).as_posix()


def _is_excluded(path: Path) -> bool:
    return any(part in EXCLUDED_PARTS for part in path.parts)


def _is_production_candidate(root: Path, path: Path) -> bool:
    return (
        path.is_file()
        and not path.name.startswith(".")
        and path.name != "__init__.py"
        and not _is_excluded(path.relative_to(root))
        and "scaffold_drafts" not in path.parts
    )


def _production_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for dirname in PRODUCTION_DIRS:
        base = root / dirname
        if base.exists():
            files.extend(path for path in base.rglob("*.py") if _is_production_candidate(root, path))
    # 根目录 .py 全部纳入“根脚本/入口”范围，再按真实用途分类；
    # 不用白名单漏掉一次性导出/探测脚本。
    files.extend(path for path in root.glob("*.py") if _is_production_candidate(root, path))
    return sorted(set(files), key=lambda path: path.relative_to(root).as_posix())


def _historical_copies(root: Path) -> list[dict]:
    rows = []
    for path in sorted(root.iterdir(), key=lambda p: p.name):
        if not path.is_dir() or not path.name.startswith(HISTORY_DIR_PREFIXES):
            continue
        py_count = sum(
            1 for item in path.rglob("*.py")
            if item.is_file() and not _is_excluded(item.relative_to(root))
        )
        rows.append({
            "path": path.name + "/",
            "python_files": py_count,
            "classification": "historical_or_build_artifact",
            "protection": "不得在本工具中删除；先确认是否为历史证据、永久备份或构建产物",
        })
    return rows


def _domain(path: str) -> str:
    top_domains = (
        ("tools/", "tooling.architecture_and_quality"),
        ("launcher/", "entry.launcher"),
        ("shared/", "platform.shared"),
        ("plugins/", "integrations.plugins"),
        ("packaging/", "entry.packaging"),
        ("migrations/", "platform.migrations"),
        ("macros/", "integrations.macros"),
    )
    for prefix, domain in top_domains:
        if path.startswith(prefix):
            return domain
    if "/" not in path:
        return "entry.root"
    stem = Path(path).stem
    for prefix, domain in DOMAIN_PREFIXES:
        if stem.startswith(prefix):
            return domain
    return "core.unclassified"


def _module_name_for_path(path: str) -> str:
    return path[:-3].replace("/", ".") if path.endswith(".py") else path


def _read_text(root: Path, path: str) -> str:
    try:
        return (root / path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def _test_refs(root: Path, module_stem: str) -> list[str]:
    refs = []
    for test_dir in ("tests", "test_50w", "core/tests"):
        base = root / test_dir
        if not base.exists():
            continue
        for path in base.rglob("test_*.py"):
            if _is_excluded(path.relative_to(root)):
                continue
            text = _read_text(root, path.relative_to(root).as_posix())
            if module_stem in text:
                refs.append(path.relative_to(root).as_posix())
    return sorted(refs)


def _path_entry_reasons(path: str, text: str) -> list[str]:
    reasons = []
    explicit = {
        "main.py", "xiaoxi_launcher.py", "packaging/xiaoxi_entry.py",
        "xiaoxi_background_agent.py", "xiaoxi_video_watching.py",
        "xiaoxi_visible_news_learning.py", "xiaoxi_visible_video_watching.py",
    }
    special = {
        "core/stock_launcher.py": "stock_standalone_entrypoint",
        "core/stock_analysis_gui.py": "stock_standalone_entrypoint",
        "macros/macro_recorder.py": "standalone_tk_demo_not_gui_implementation",
        "tools/arch_health/_cli_common.py": "sibling_script_import",
        "register_engines.py": "engine_registration_entry",
    }
    if path in explicit:
        reasons.append("explicit_entrypoint")
    prefix_rules = (
        ("plugins/", ("register", "Plugin"), "plugin_discovery_candidate"),
        ("tools/", ("def main(", "__main__"), "cli_entrypoint"),
        ("migrations/", ("__main__",), "migration_cli_entrypoint"),
        ("packaging/", ("__main__", "Analysis("), "packaging_entrypoint"),
    )
    for prefix, markers, reason in prefix_rules:
        if path.startswith(prefix) and any(marker in text for marker in markers):
            reasons.append(reason)
    if path in special:
        reasons.append(special[path])
    if path.startswith(("core/tests/", "tests/", "test_50w/")):
        reasons.append("protected_test_asset")
    return reasons


def _entry_reason(path: str, text: str, graph_node: dict) -> list[str]:
    reasons = _path_entry_reasons(path, text)
    dynamic = graph_node.get("dynamic", {})
    if dynamic.get("import_calls") or dynamic.get("module_getattr") or dynamic.get("class_getattr"):
        reasons.append("dynamic_import_or_getattr_in_file")
    return reasons


def _classification(callers: list[str], test_refs: list[str], entry_reasons: list[str],
                    dynamic_target: bool) -> tuple[str, str]:
    if entry_reasons:
        return "active_entry_or_dynamic", "保留；核对入口/注册/打包链路，不按零直接调用归档"
    if callers:
        return "active", "保留并纳入对应责任域；按 Task 6+ 收敛边界"
    if test_refs:
        return "test_only_or_indirect", "复核是否测试专用/动态入口；禁止仅凭测试引用判活或删测试"
    if dynamic_target:
        return "review_dynamic_target", "存在字符串/动态导入候选，必须人工核对后再决定"
    return "review_zero_reference", "静态零调用方：执行全文/配置/插件/打包复核后才允许归档"


def _data_owner(text: str) -> str:
    markers = (
        ("project_state.json", "project_lifecycle"),
        ("task_plans", "task_plan"),
        ("正文.md", "chapter_manuscript"),
        ("setting", "setting_cards_or_repository"),
        ("outline", "outline_files"),
        ("timeline", "timeline"),
        ("world_state", "world_state"),
        ("memory", "memory_store"),
        ("config", "configuration"),
    )
    hits = [owner for marker, owner in markers if marker in text]
    return ", ".join(hits) if hits else "none_detected_or_unknown"


def _text_reference_index(scan_root: Path, files: list[Path]) -> dict[str, set[str]]:
    """一次读取所有生产文件，建立文件名词干到引用文件的宽松索引。"""
    import re
    index: dict[str, set[str]] = defaultdict(set)
    for path in files:
        rel = path.relative_to(scan_root).as_posix()
        if rel == "tools/arch_health/module_inventory.py":
            continue  # 裁决表会提及待复核模块名，不能算真实消费方
        text = _read_text(scan_root, rel)
        for match in re.finditer(r"[A-Za-z_][A-Za-z0-9_]*", text):
            token = match.group(0)
            if token in {"py", "core", "tools", "tests", "system", "json"}:
                continue
            index[token].add(rel)
    return index


def _review_checks(item: dict) -> dict:
    stem = Path(item["path"]).stem
    return {
        "text_search": "pending_or_performed",
        "search_terms": [stem, item["module"], f'"{stem}"', f"'{stem}'"],
        "search_scope": "production py + json/toml/yaml/ini/spec + tests + packaging + docs/module_cards",
        "dynamic_search": "importlib/import_module/__import__/__getattr__/entry_points/spec hiddenimports",
        "status": "待人工复核" if item["classification"].startswith("review_") else "分类建议已生成",
    }


def _dynamic_target(stem: str, graph_modules: dict) -> bool:
    return any(
        stem in candidate
        for other in graph_modules.values()
        for candidate in other.get("dynamic", {}).get("import_calls", [])
    )


def _final_classification(rel: str, path: Path, entry_reasons: list[str],
                          callers: list[str], test_refs: list[str],
                          dynamic_target: bool) -> tuple[str, str]:
    classification, action = _classification(callers, test_refs, entry_reasons, dynamic_target)
    if rel.startswith("core/tests/"):
        return "protected_test_asset", "受保护测试资产；不参与生产死代码判定"
    if path.name == "__init__.py":
        return "package_init_or_lazy_export", "包初始化/懒加载导出；按包公开 API 与副作用复核，不能按零直接调用归档"
    if rel in REVIEW_VERDICTS:
        return REVIEW_VERDICTS[rel]
    entry_set = {
        "explicit_entrypoint", "cli_entrypoint", "migration_cli_entrypoint",
        "packaging_entrypoint", "stock_standalone_entrypoint",
        "sibling_script_import", "plugin_discovery_candidate",
    }
    if entry_set.intersection(entry_reasons):
        return "active_entrypoint", "入口/独立脚本/打包或同目录工具依赖；保留"
    return classification, action


def _module_item(scan_root: Path, path: Path, graph_modules: dict,
                 reverse: dict, text_index: dict[str, set[str]]) -> dict:
    rel = path.relative_to(scan_root).as_posix()
    module = _module_name_for_path(rel)
    node = graph_modules.get(module, {})
    callers = sorted(reverse.get(module, []))
    if not callers and module.endswith(".py"):
        callers = sorted(reverse.get(module[:-3], []))
    text = _read_text(scan_root, rel)
    stem = path.stem
    test_refs = _test_refs(scan_root, stem)
    entry_reasons = _entry_reason(rel, text, node)
    dynamic_target = _dynamic_target(stem, graph_modules)
    classification, action = _final_classification(
        rel, path, entry_reasons, callers, test_refs, dynamic_target
    )
    dynamic_info = node.get("dynamic", {})
    source_dynamic = bool(
        dynamic_info.get("import_calls") or dynamic_info.get("module_getattr")
        or dynamic_info.get("class_getattr")
    )
    item = {
        "path": rel,
        "module": module[:-3] if module.endswith(".py") else module,
        "domain": _domain(rel),
        "lines": len(text.splitlines()),
        "static_caller_count": len(callers),
        "callers": callers,
        "text_reference_files": sorted(ref for ref in text_index.get(stem, set()) if ref != rel),
        "text_reference_note": "宽松标识符命中，含字符串/注释/文档，仅用于人工复核，不等于真实调用",
        "test_refs": test_refs,
        "entry_reasons": entry_reasons,
        "dynamic_candidate": dynamic_target or source_dynamic,
        "dynamic_source_candidate": source_dynamic,
        "dynamic_target": dynamic_target,
        "classification": classification,
        "recommended_action": action,
        "data_owner": _data_owner(text),
        "packaging": {
            "auto_discovered": rel.startswith(("core/", "shared/", "plugins/")),
            "note": "xiaoxi.spec 自动收集 core/shared/plugins 的 .py/.pyd；移动/删除仍须重建打包验证",
        },
        "exit_condition": (
            "Task 17：完成全文+动态+测试+打包复核；有真实替代与备份后才允许归档"
            if classification in REVIEW_QUEUE_CLASSIFICATIONS
            else "随所属责任域迁移；兼容壳须登记调用方与删除条件"
        ),
    }
    item["verification"] = _review_checks(item)
    return item


def _coverage_diff(scan_root: Path, files: list[Path], graph_modules: dict) -> tuple[list[str], list[str]]:
    expected = {
        path.relative_to(scan_root).as_posix()[:-3].replace("/", ".")
        for path in files
    }
    for dirname in PRODUCTION_DIRS:
        base = scan_root / dirname
        if (base / "__init__.py").exists():
            expected.add(dirname)
        for path in base.rglob("__init__.py"):
            if not _is_excluded(path.relative_to(scan_root)):
                expected.add(path.parent.relative_to(scan_root).as_posix().replace("/", "."))
    expected.discard("")
    actual = set(graph_modules) - {"", ".vulture_whitelist"}
    return sorted(expected - actual), sorted(actual - expected)


def collect_inventory(root: Path | None = None) -> dict:
    """收集生产资产；root 可注入临时目录用于测试。"""
    scan_root = root or ROOT
    graph = build_graph(scan_root, [*PRODUCTION_DIRS, "*.py"])
    graph_modules = graph.get("modules", {})
    reverse = graph.get("reverse", {})
    files = _production_files(scan_root)
    text_index = _text_reference_index(scan_root, files)
    modules = [
        _module_item(scan_root, path, graph_modules, reverse, text_index)
        for path in files
    ]

    missing_graph, extra_graph = _coverage_diff(scan_root, files, graph_modules)
    coverage_by_top = Counter(
        item["path"].split("/", 1)[0] for item in modules
    )
    summary = Counter(item["classification"] for item in modules)
    review_queue = []
    for item in modules:
        if item["classification"] not in REVIEW_QUEUE_CLASSIFICATIONS:
            continue
        verification = item["verification"]
        review_queue.append({
            "path": item["path"],
            "classification": item["classification"],
            "reason": item["recommended_action"],
            "search_terms": list(verification["search_terms"]),
        })
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(scan_root),
        "graph_version": graph.get("graph_version", 1),
        "coverage": {
            "production_files": len(modules),
            "graph_modules": len(graph_modules),
            "missing_graph_modules": missing_graph,
            "extra_graph_modules": extra_graph,
            "coverage_complete": not missing_graph and not extra_graph,
            "by_top_level": dict(sorted(coverage_by_top.items())),
            "scope": [*PRODUCTION_DIRS, "根目录 *.py（全部，排除历史/构建目录）"],
            "excluded": sorted(EXCLUDED_PARTS),
        },
        "summary": dict(sorted(summary.items())),
        "modules": modules,
        "historical_copies": _historical_copies(scan_root),
        "protected_assets": list(PROTECTED_ASSETS),
        "review_queue": review_queue,
        "historical_dead48": _historical_dead48(scan_root),
    }


def _historical_dead48(scan_root: Path) -> dict:
    """对照 2026-10-13 DEAD48，避免把历史名单当当前事实。"""
    script = scan_root / "test_output" / "交接_休眠模块清理与接线_20261013" / "verify_dormant_modules.py"
    if not script.exists():
        return {"status": "baseline_not_found", "present": []}
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"))
        names = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "DEAD48"
                for target in node.targets
            ):
                names = ast.literal_eval(node.value)
        present = []
        for name in names:
            candidates = [
                *(scan_root / "core").glob(f"{name}.py"),
                *scan_root.glob(f"{name}.py"),
                *(scan_root / "launcher").glob(f"{name}.py"),
            ]
            present.extend(path.relative_to(scan_root).as_posix() for path in candidates)
        return {
            "status": "historical_only",
            "baseline_count": len(names),
            "present_count": len(present),
            "present": present,
            "note": "仍存在不等于仍零引用；必须按当前调用链重新核实",
        }
    except (OSError, SyntaxError, ValueError) as exc:
        return {"status": "parse_failed", "error": str(exc), "present": []}


def _md_table(rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)


def render_markdown(report: dict) -> str:
    coverage = report["coverage"]
    lines = [
        "# 全量模块资产台账与终局分类",
        "",
        f"- 生成时间：{report['generated_at']}",
        f"- 生产 Python 文件：**{coverage['production_files']}**；"
        f"依赖图模块：{coverage.get('graph_modules', 'n/a')}",
        f"- 顶层分布：`{json.dumps(coverage.get('by_top_level', {}), ensure_ascii=False)}`",
        "- 口径：静态调用方来自 v2 完整模块图；全文/配置/插件/打包复核未完成的零引用项只进队列，不判删除。",
        "",
        "## 1. 分类汇总",
        "",
        _md_table([["分类", "数量"]] + [[key, str(value)] for key, value in report["summary"].items()]),
        "",
        "## 2. 优先复核队列",
        "",
        f"共 **{len(report['review_queue'])}** 项。以下仅表示需要复核，不表示已确认死代码。",
        "",
        _md_table([["文件", "分类", "下一步"]] + [
            [f"`{row['path']}`", row["classification"], row["reason"]]
            for row in report["review_queue"][:160]
        ]),
    ]
    if len(report["review_queue"]) > 160:
        lines.append(f"\n> 仅展示前 160 项，完整 {len(report['review_queue'])} 项见 JSON `review_queue`。")
    lines += [
        "",
        "## 3. 历史副本与构建目录",
        "",
        _md_table([["目录", "Python 文件", "处置"]] + [
            [f"`{row['path']}`", str(row["python_files"]), row["classification"]]
            for row in report["historical_copies"]
        ]),
        "",
        "## 4. 历史 DEAD48 对照",
        "",
        f"`{json.dumps(report.get('historical_dead48', {}), ensure_ascii=False)}`",
        "",
        "## 5. 受保护资产",
        "",
        _md_table([["路径", "保护规则"]] + [
            [f"`{row['path']}`", row["protection"]] for row in report["protected_assets"]
        ]),
        "",
        "## 6. 全量生产模块",
        "",
        "完整调用方、测试、数据所有权、动态候选和退出条件见同名 `.json` 的 `modules`。",
        "",
        _md_table([["文件", "责任域", "行数", "调用方", "测试", "分类", "数据所有权"]] + [
            [f"`{item['path']}`", str(item["domain"]), str(item["lines"]),
             str(item["static_caller_count"]), str(len(item["test_refs"])),
             str(item["classification"]), str(item["data_owner"])]
            for item in report["modules"]
        ]),
        "",
    ]
    return "\n".join(lines)


def write_outputs(report: dict, json_path: Path, md_path: Path) -> None:
    """写出机器可读 JSON 与人工 Markdown。"""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="只读生成全量模块资产台账")
    parser.add_argument("--json", default="test_output/架构重建_20261204/module_inventory.json")
    parser.add_argument("--markdown", default="test_output/架构重建_20261204/module_inventory.md")
    args = parser.parse_args(argv)
    report = collect_inventory()
    write_outputs(report, ROOT / args.json, ROOT / args.markdown)
    print(f"INVENTORY-OK files={report['coverage']['production_files']} "
          f"review={len(report['review_queue'])} history={len(report['historical_copies'])}")
    print("summary", json.dumps(report["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
