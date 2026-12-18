"""pre_edit_check --session 可选协调检查及旧调用兼容测试。"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "pre_edit_check.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("tools_pre_edit_check", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


guard = _load_tool()


@pytest.fixture()
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "core" / "a.py").write_text("x\n", encoding="utf-8")
    (root / "tools").mkdir()
    monkeypatch.setattr(guard, "PROJECT_ROOT", root)
    home = tmp_path / "control"
    monkeypatch.setenv("XIAOXI_SESSION_CONTROL_HOME", str(home))
    return root, home


def _session(home, sid, status="active"):
    directory = home / "sessions"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{sid}.json").write_text(json.dumps({
        "schema_version": "session/1.0",
        "session_id": sid,
        "task_id": "t",
        "status": status,
        "claimed_targets": [],
        "updated_at": "2026-12-06T00:00:00+08:00",
        "last_heartbeat_at": "2099-01-01T00:00:00+08:00",
        "next_action": "test",
    }), encoding="utf-8")


def _claim(home, sid, path, status="active", token="token-1", reviewed_hash=None):
    directory = home / "claims" / "files"
    directory.mkdir(parents=True, exist_ok=True)
    key = path.replace("/", "__").lower()
    payload = {
        "path": path, "mode": "file_write", "session_id": sid,
        "status": status, "token": token, "generation": 1,
    }
    if reviewed_hash is not None:
        payload["reviewed_hash"] = reviewed_hash
    (directory / f"{key}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_legacy_call_without_session_is_unchanged(project):
    root, home = project
    assert guard.main(["core/a.py"]) == 0
    assert not home.exists(), "未传 --session 且非共享资产时不应创建协调台账"


def test_missing_session_claim_only_warns_for_normal_file(project, capsys):
    root, home = project
    _session(home, "a")
    code = guard.main(["core/a.py", "--session", "a"])
    assert code == 0
    assert "SESSION-CLAIM-MISSING" in capsys.readouterr().out


def test_other_active_claim_blocks_and_same_owner_passes(project, capsys):
    root, home = project
    _session(home, "a")
    _session(home, "b")
    digest = hashlib.sha256((root / "core/a.py").read_bytes()).hexdigest()[:16]
    _claim(home, "a", "core/a.py", reviewed_hash=digest)
    assert guard.main(["core/a.py", "--session", "b"]) == 3
    out = capsys.readouterr().out
    assert "SESSION-CLAIM-CONFLICT" in out
    assert "owner=a" in out
    assert guard.main(["core/a.py", "--session", "a"]) == 0
    assert "SESSION-CLAIM-OK" in capsys.readouterr().out


def test_exact_file_review_hash_precedes_parent_directory_hash(project, capsys):
    root, home = project
    _session(home, "a")
    current = hashlib.sha256((root / "core/a.py").read_bytes()).hexdigest()[:16]
    _claim(home, "a", "core", reviewed_hash="dir:stale-directory-hash")
    _claim(home, "a", "core/a.py", reviewed_hash=current)
    assert guard.main(["core/a.py", "--session", "a"]) == 0
    assert "SESSION-CLAIM-OK" in capsys.readouterr().out


def test_shared_asset_without_session_strict_when_claimed(project):
    root, home = project
    asset = root / "tools" / "run_regression_gate.py"
    asset.write_text("# gate\n", encoding="utf-8")
    _session(home, "a")
    _claim(home, "a", "tools/run_regression_gate.py")
    assert guard.main(["tools/run_regression_gate.py"]) == 3


def test_control_unavailable_is_explicit_and_does_not_block_normal_file(project, monkeypatch, capsys):
    root, home = project
    target = home / "sessions"
    target.mkdir(parents=True)
    target.joinpath("a.json").write_text("bad", encoding="utf-8")
    code = guard.main(["core/a.py", "--session", "a"])
    assert code == 0
    assert "SESSION-CHECK-DEGRADED" in capsys.readouterr().out


def test_missing_session_id_returns_4(project):
    root, _ = project
    assert guard.main(["core/a.py", "--session", "unknown"]) == 4


def test_existing_readonly_block_still_wins(project, monkeypatch):
    root, home = project
    _session(home, "a")
    monkeypatch.setattr(guard, "_stat_readonly", lambda target: True)
    assert guard.main(["core/a.py", "--session", "a"]) == 1


def test_help_skips_file_and_session_checks(monkeypatch, capsys):
    def forbidden_parse(argv):
        raise AssertionError("help 必须先于参数解析和文件检查短路")

    monkeypatch.setattr(guard, "_parse_args", forbidden_parse)
    assert guard.main(["--help"]) == 0
    assert "用法:" in capsys.readouterr().out
    assert guard.main(["-h", "--session", "some-session"]) == 0
