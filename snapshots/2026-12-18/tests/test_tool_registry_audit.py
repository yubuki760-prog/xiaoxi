"""tools/tool_registry_audit.py 的临时仓库行为测试（不依赖真实大仓）。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOL = PROJECT_ROOT / "tools" / "tool_registry_audit.py"
INDEX_REL = "docs/索引_工具与闸门.md"


def _write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_root(tmp_path: Path, agents: str = "# AGENTS\n", index: str = "# 工具索引\n") -> Path:
    root = tmp_path / "mini_root"
    (root / "tools").mkdir(parents=True)
    (root / "docs").mkdir(parents=True)
    _write(root / "AGENTS.md", agents)
    _write(root / INDEX_REL, index)
    return root


def _add_tool(root: Path, name: str, text: str = "") -> Path:
    return _write(root / "tools" / name, text)


def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _json_report(proc: subprocess.CompletedProcess[str]) -> dict:
    assert proc.stdout.strip(), proc.stderr
    return json.loads(proc.stdout)


def test_unregistered_tool_exits_1_and_is_classified(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="已登记 alpha.py")
    _add_tool(root, "alpha.py")
    _add_tool(root, "orphan.py")
    _write(root / INDEX_REL, "tools/alpha.py\n")

    proc = _run(root, "--json")

    assert proc.returncode == 1, proc.stderr
    report = _json_report(proc)
    assert report["unregistered_tools"] == ["orphan.py"]
    tools = {item["name"]: item for item in report["tools"]}
    assert tools["orphan.py"]["classification"] == "unregistered"
    assert tools["alpha.py"]["classification"] == "manual"
    assert report["ok"] is False


def test_broken_document_path_exits_1(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="alpha.py")
    _add_tool(root, "alpha.py")
    _write(root / INDEX_REL, "tools/alpha.py\npython tools/ghost.py --check\n")

    proc = _run(root, "--json")

    assert proc.returncode == 1, proc.stderr
    report = _json_report(proc)
    assert [item["path"] for item in report["broken_doc_paths"]] == ["tools/ghost.py"]
    assert report["broken_doc_paths"][0]["document"] == INDEX_REL


def test_hardcoded_count_drift_fails_then_matching_count_passes(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="当前共有 3 个顶层脚本。alpha.py")
    _add_tool(root, "alpha.py")
    _write(root / INDEX_REL, "tools/alpha.py\n")

    proc = _run(root, "--json")

    assert proc.returncode == 1, proc.stderr
    mismatch = _json_report(proc)["count_mismatches"]
    assert len(mismatch) == 1
    assert mismatch[0]["documented"] == 3
    assert mismatch[0]["actual"] == 1

    _write(root / "AGENTS.md", "当前共有 1 个顶层脚本。alpha.py")
    fixed = _run(root, "--json")
    assert fixed.returncode == 0, fixed.stderr
    assert _json_report(fixed)["count_mismatches"] == []


def test_healthy_root_passes_classifies_tools_and_ignores_placeholders(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="顶层脚本数量以目录扫描为准，不写硬编码数量。")
    _add_tool(root, "run_regression_gate.py", "gate_tool.py\n")
    _add_tool(root, "gate_tool.py")
    _add_tool(root, "tested.py")
    _add_tool(root, "manual.py")
    _add_tool(root, "__init__.py")
    _write(
        root / "AGENTS.md",
        "不硬编码顶层脚本数；run_regression_gate.py、gate_tool.py、tested.py、manual.py。\n"
        "占位示例：tools/<tool_name>.py；通配符示例：tools/missing_*.py。\n",
    )
    _write(
        root / INDEX_REL,
        "tools/run_regression_gate.py tools/gate_tool.py tools/tested.py tools/manual.py\n"
        "另见 tools/<name>.py 和 tools/no_match_*.py，均不应报失效。\n",
    )
    _write(root / "tests" / "test_mentions.py", "assert 'tested.py' in TEXT\n# gate_tool.py\n")

    proc = _run(root, "--json")

    assert proc.returncode == 0, proc.stderr
    report = _json_report(proc)
    assert report["ok"] is True
    assert report["unregistered_tools"] == []
    assert report["broken_doc_paths"] == []
    assert report["count_mismatches"] == []
    tools = {item["name"]: item for item in report["tools"]}
    assert set(tools) == {
        "run_regression_gate.py", "gate_tool.py", "tested.py", "manual.py"
    }
    assert tools["gate_tool.py"]["classification"] == "gate"
    assert tools["tested.py"]["classification"] == "pytest"
    assert tools["manual.py"]["classification"] == "manual"
    assert tools["run_regression_gate.py"]["classification"] == "manual"


def test_angle_bracketed_document_path_is_placeholder(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="alpha.py")
    _add_tool(root, "alpha.py")
    _write(root / INDEX_REL, "后续工具见 <tools/not_created.py>，当前不校验。\n")

    proc = _run(root, "--json")

    assert proc.returncode == 0, proc.stderr
    assert _json_report(proc)["broken_doc_paths"] == []


def test_filename_mention_does_not_match_longer_filename(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="longer_alpha.py")
    _add_tool(root, "alpha.py")
    _add_tool(root, "longer_alpha.py")

    proc = _run(root, "--json")

    assert proc.returncode == 1, proc.stderr
    report = _json_report(proc)
    assert report["unregistered_tools"] == ["alpha.py"]


def test_default_output_lists_every_tool_classification(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="alpha.py")
    _add_tool(root, "alpha.py")

    proc = _run(root)

    assert proc.returncode == 0, proc.stderr
    assert "[manual] alpha.py" in proc.stdout
    assert "tools=1" in proc.stdout
    assert "PASS" in proc.stdout


def test_excluded_backup_test_output_runtime_are_not_scanned(tmp_path: Path) -> None:
    root = _make_root(tmp_path, agents="manual.py")
    _add_tool(root, "manual.py")
    for excluded in ("backup", "test_output", ".runtime"):
        _write(root / excluded / "tools" / "ignored.py")
        _write(root / "tools" / excluded / "ignored.py")
        _write(root / "tests" / excluded / "test_noise.py", "manual.py\n")

    proc = _run(root, "--json")

    assert proc.returncode == 0, proc.stderr
    report = _json_report(proc)
    assert [item["name"] for item in report["tools"]] == ["manual.py"]
    assert report["tools"][0]["classification"] == "manual"


def test_bad_root_and_arguments_exit_2(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist"
    assert _run(missing).returncode == 2

    file_root = _write(tmp_path / "not_a_directory")
    assert _run(file_root).returncode == 2

    no_tools = _make_root(tmp_path / "other", agents="", index="")
    (no_tools / "tools").rmdir()
    assert _run(no_tools).returncode == 2

    root = _make_root(tmp_path)
    assert _run(root, "--unknown-option").returncode == 2


def _load_module_cards(name: str):
    import importlib.util
    import sys

    tools_dir = str(PROJECT_ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    path = PROJECT_ROOT / "tools" / "gen_module_cards.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_module_cards_help_short_circuits_before_lock_and_generation(monkeypatch, capsys):
    module = _load_module_cards("gen_module_cards_help_test")

    def forbidden(*args, **kwargs):
        raise AssertionError("--help 不得获取写锁或生成模块卡")

    monkeypatch.setattr(module, "_main_locked", forbidden)
    assert module.main(["--help"]) == 0
    assert "用法" in capsys.readouterr().out
    assert module.main(["-h"]) == 0


def test_module_cards_only_missing_value_is_usage_error(monkeypatch, capsys):
    module = _load_module_cards("gen_module_cards_args_test")
    monkeypatch.setattr(module, "_main_locked", lambda *args: 0)

    assert module.main(["--only"]) == 2
    assert "--only 需要模块名" in capsys.readouterr().err
