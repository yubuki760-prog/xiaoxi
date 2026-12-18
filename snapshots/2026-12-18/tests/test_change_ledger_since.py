"""change_ledger 本会话基线、路径过滤和 JSON 对账兼容测试。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "change_ledger.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("tools_change_ledger", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ledger = _load_tool()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "tools").mkdir()
    (root / "core" / "a.py").write_text("a1\n", encoding="utf-8")
    (root / "core" / "b.py").write_text("b1\n", encoding="utf-8")
    snap_dir = tmp_path / "snapshots"
    monkeypatch.setattr(ledger, "PROJECT_ROOT", root)
    monkeypatch.setattr(ledger, "SNAP_DIR", snap_dir)
    return root, snap_dir


def _snapshot(label=None):
    return ledger.save_snapshot(label=label)


def test_snapshot_label_and_diff_since_uses_own_base(env):
    root, snap_dir = env
    base = _snapshot("session-a")
    assert base["label"] == "session-a"
    (root / "core" / "a.py").write_text("a2\n", encoding="utf-8")
    other = _snapshot("session-b")
    (root / "core" / "b.py").write_text("b2\n", encoding="utf-8")

    result = ledger.diff_since(base["path"], paths=["core/a.py"])
    assert result["changed"] == ["core/a.py"]
    assert result["added"] == []
    assert result["removed"] == []
    assert result["base_snapshot"] == Path(base["path"]).name

    # 即使全局最新快照只含 a 的变化，b 的变化也不能被吞掉。
    result_all = ledger.diff_since(base["path"])
    assert set(result_all["changed"]) == {"core/a.py", "core/b.py"}
    assert Path(other["path"]).is_file()


def test_diff_since_supports_json_cli_and_path_filters(env, capsys):
    root, _ = env
    base = _snapshot()
    (root / "core" / "a.py").write_text("a3\n", encoding="utf-8")
    code = ledger.main(["diff", "--since", base["path"], "--paths", "core/a.py", "--json"])
    assert code == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    assert payload["changed"] == ["core/a.py"]
    assert payload["scan_scope"] == ["core/a.py"]


def test_missing_since_snapshot_returns_exit_5(env):
    code = ledger.main(["diff", "--since", "missing.json"])
    assert code == 5


def test_legacy_watch_diff_status_still_work(env):
    root, _ = env
    assert ledger.main(["watch"]) == 0
    (root / "core" / "a.py").write_text("legacy\n", encoding="utf-8")
    assert ledger.main(["watch"]) == 0
    assert ledger.main(["diff"]) == 0
    assert ledger.main(["status"]) == 0


def test_status_since_and_snapshot_cli(env):
    root, _ = env
    base = _snapshot()
    (root / "core" / "b.py").write_text("status\n", encoding="utf-8")
    assert ledger.main(["status", "--since", base["path"], "--paths", "core/b.py"]) == 0
    assert ledger.main(["snapshot", "--label", "中文 任务"]) == 0


def test_paths_must_stay_inside_project(env):
    base = _snapshot()
    with pytest.raises(ValueError):
        ledger.diff_since(base["path"], paths=["../outside.py"])
