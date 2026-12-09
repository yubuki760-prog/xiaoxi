"""模块资产盘点器的分类、覆盖与历史副本隔离测试。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH_DIR = ROOT / "tools" / "arch_health"
if str(ARCH_DIR) not in sys.path:
    sys.path.insert(0, str(ARCH_DIR))


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "arch_health_module_inventory", ARCH_DIR / "module_inventory.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


inventory = _load_module()


def _write(path: Path, text: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture_root(tmp_path: Path) -> Path:
    _write(tmp_path / "core" / "__init__.py")
    _write(tmp_path / "core" / "used.py", "VALUE = 1\n")
    _write(tmp_path / "core" / "orphan.py", "VALUE = 2\n")
    _write(tmp_path / "core" / "dynamic_plugin.py")
    _write(tmp_path / "core" / "controller.py", "from .used import VALUE\n")
    _write(
        tmp_path / "main.py",
        "import importlib\n"
        "importlib.import_module('core.dynamic_plugin')\n"
        "from core.controller import VALUE\n",
    )
    _write(tmp_path / "tests" / "test_used.py", "from core.used import VALUE\n")
    _write(tmp_path / "packaging" / "xiaoxi.spec", "for pkg in ('core',):\n")
    _write(tmp_path / "legacy_th71_work" / "th2" / "core" / "orphan.py")
    _write(tmp_path / "backup_gui_20261010" / "gui.py")
    return tmp_path


def _assert_history_separated(report: dict) -> None:
    paths = {item["path"] for item in report["modules"]}
    assert not any("legacy_th71_work" in path for path in paths)
    assert not any("backup_gui" in path for path in paths)
    history = {item["path"] for item in report["historical_copies"]}
    assert any("legacy_th71_work" in path for path in history)
    assert any("backup_gui" in path for path in history)


def test_inventory_covers_production_and_separates_history(tmp_path):
    root = _fixture_root(tmp_path)
    report = inventory.collect_inventory(root)

    paths = {item["path"] for item in report["modules"]}
    assert {"core/used.py", "core/orphan.py", "main.py"} <= paths
    _assert_history_separated(report)
    assert report["coverage"]["production_files"] == len(report["modules"])
    assert report["coverage"]["coverage_complete"] is True
    assert report["coverage"]["missing_graph_modules"] == []


def test_orphan_and_dynamic_have_distinct_dispositions(monkeypatch, tmp_path):
    root = _fixture_root(tmp_path)
    monkeypatch.setattr(inventory, "ROOT", root)
    report = inventory.collect_inventory()
    by_path = {item["path"]: item for item in report["modules"]}

    orphan = by_path["core/orphan.py"]
    assert orphan["static_caller_count"] == 0
    assert orphan["classification"] == "review_zero_reference"
    assert orphan["verification"]["text_search"] == "pending_or_performed"
    assert orphan["exit_condition"]

    dynamic = by_path["core/dynamic_plugin.py"]
    assert dynamic["dynamic_candidate"] is True
    assert dynamic["classification"] != "candidate_archive"


def test_test_only_and_protected_assets_are_explicit(monkeypatch, tmp_path):
    root = _fixture_root(tmp_path)
    monkeypatch.setattr(inventory, "ROOT", root)
    report = inventory.collect_inventory()
    by_path = {item["path"]: item for item in report["modules"]}

    used = by_path["core/used.py"]
    assert used["test_refs"] == ["tests/test_used.py"]
    assert used["packaging"]["auto_discovered"] is True
    for item in report["protected_assets"]:
        assert item["protection"]
    assert any("tests/" in item["path"] or "test_50w/" in item["path"]
               for item in report["protected_assets"])


def test_markdown_and_json_roundtrip(tmp_path):
    report = {
        "generated_at": "2026-12-04T00:00:00",
        "root": str(tmp_path),
        "coverage": {"production_files": 1, "by_top_level": {"core": 1}},
        "summary": {"active": 1},
        "modules": [{
            "path": "core/a.py", "domain": "platform", "lines": 3,
            "static_caller_count": 1, "test_refs": [], "dynamic_candidate": False,
            "classification": "active", "data_owner": "unknown",
            "exit_condition": "n/a", "verification": {"text_search": "pending_or_performed"},
        }],
        "historical_copies": [],
        "protected_assets": [{"path": "tests/", "protection": "protected"}],
        "review_queue": [],
    }
    json_path = tmp_path / "inventory.json"
    md_path = tmp_path / "inventory.md"
    inventory.write_outputs(report, json_path, md_path)
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded["modules"][0]["path"] == "core/a.py"
    text = md_path.read_text(encoding="utf-8")
    assert "core/a.py" in text
    assert "禁止删除" in text or "protected" in text
