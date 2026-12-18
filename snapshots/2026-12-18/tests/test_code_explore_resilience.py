"""代码探索工具对并行文件变化与损坏索引的韧性。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "explore" / "code_explore.py"
SPEC = importlib.util.spec_from_file_location("code_explore_under_test", MODULE_PATH)
explore = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(explore)


def test_parse_file_missing_during_scan_returns_none(tmp_path):
    missing = tmp_path / "removed.py"

    assert explore.parse_file(missing) is None


def test_build_index_skips_unreadable_and_continues(tmp_path, monkeypatch):
    good = tmp_path / "good.py"
    good.write_text("def stable_symbol():\n    return 1\n", encoding="utf-8")
    missing = tmp_path / "missing.py"
    monkeypatch.setattr(explore, "ROOT", tmp_path)
    monkeypatch.setattr(explore, "iter_py_files", lambda: iter([missing, good]))

    index = explore.build_index()

    assert index["meta"]["file_count"] == 1
    assert any(item["name"] == "stable_symbol" for item in index["functions"])


def test_query_index_bad_json_exits_cleanly(tmp_path, monkeypatch, capsys):
    index_path = tmp_path / "code_index.json"
    index_path.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(explore, "INDEX_PATH", index_path)

    with pytest.raises(SystemExit) as raised:
        explore.cmd_query_index(["stable"])
    assert raised.value.code == 1
    assert "索引" in capsys.readouterr().out


def test_query_skips_non_dict_entries(tmp_path, monkeypatch, capsys):
    index_path = tmp_path / "code_index.json"
    index_path.write_text(json.dumps({
        "functions": ["bad", {"name": "stable_symbol", "file": "a.py", "lineno": 1}],
        "classes": [],
        "methods": [],
    }), encoding="utf-8")
    monkeypatch.setattr(explore, "INDEX_PATH", index_path)

    explore.cmd_query_index(["stable"])

    assert "stable_symbol" in capsys.readouterr().out
