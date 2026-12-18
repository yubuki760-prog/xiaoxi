"""全局优先级与进程恢复；从 test_sessionctl 拆出避免测试文件膨胀。"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("sessionctl_priority_test", ROOT / "tools/sessionctl.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ctl = _load()


@pytest.fixture
def store(tmp_path):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "core/a.py").write_text("one\n", encoding="utf-8")
    (root / "docs/spec.md").write_text("spec\n", encoding="utf-8")
    return ctl.ControlStore(tmp_path / "control", project_root=root)


def _start(store, sid, task="task"):
    store.start(task=task, session_id=sid, next_action="test")


def test_global_critical_priority_blocks_other_tasks_until_closed(store):
    _start(store, "owner", "governance")
    _start(store, "other", "other")
    decision = store.decide(
        task="governance", summary="全局最高优先级", topic="priority",
        scope="global", priority="critical", owner_session="owner",
    )
    blocked = store.check_pre_edit("core/a.py", "other")
    assert blocked["blocked"] is True
    assert decision["decision_id"] in blocked["lines"][0]
    assert store.check_pre_edit("core/a.py", "owner")["blocked"] is False
    store.close_decision(decision["decision_id"], actor="user")
    assert store.check_pre_edit("core/a.py", "other")["blocked"] is False


def test_global_priority_supports_path_reservation_and_expiry(store):
    _start(store, "owner", "governance")
    _start(store, "other", "other")
    expired = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    store.decide(task="governance", summary="过期", scope="global", priority="critical",
                 owner_session="owner", scope_paths=["core/a.py"], expires_at=expired)
    assert store.global_priority("core/a.py", "other") is None
    active = store.decide(task="governance", summary="预留", scope="global", priority="critical",
                          owner_session="owner", scope_paths=["core/a.py"])
    assert store.global_priority("core/a.py", "other")["decision_id"] == active["decision_id"]
    assert store.global_priority("docs/spec.md", "other") is None


def test_legacy_decisions_default_task_scope(store):
    _start(store, "a")
    legacy = store.decide(task="task", summary="旧决策")
    assert legacy["scope"]["kind"] == "task"
    assert legacy["priority"] == "normal"
    assert legacy["status"] == "active"


def test_invalid_priority_fields_rejected(store):
    _start(store, "owner", "governance")
    with pytest.raises(ctl.ControlError):
        store.decide(task="governance", summary="坏时间", scope="global", expires_at="bad")
    with pytest.raises(ctl.ControlError):
        store.decide(task="governance", summary="坏优先级", scope="global", priority="urgent")


def test_corrupt_expiry_fails_closed_instead_of_forever_active(store):
    _start(store, "owner", "governance")
    record = store.decide(task="governance", summary="bad expiry", scope="global",
                          priority="critical", owner_session="owner")
    rows = store.read_jsonl(store.decisions_path)
    for row in rows:
        if row["decision_id"] == record["decision_id"]:
            row["expires_at"] = "not-a-time"
    store.decisions_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8",
    )
    with pytest.raises(ctl.ControlError, match=r"到期|expires"):
        store.global_priority("core/a.py", "other")


def test_legacy_launcher_pid_unknown(store):
    session = _start(store, "legacy") or store.get_session("legacy")
    assert store.classify_session(session)["state"] == "identity_unknown"


def test_persistent_identity_dead_and_pid_reused(store, monkeypatch):
    identity = importlib.import_module("session_process_identity")

    _start(store, "legacy")
    session = store.get_session("legacy")
    session["process_identity"] = {
        "pid": 4242, "pid_scope": "persistent_host",
        "process_started_at": "2026-01-01T00:00:00+00:00",
    }
    monkeypatch.setattr(identity, "process_started_at", lambda _pid: ("", "process_not_found"))
    assert store.classify_session(session)["state"] == "process_dead"
    monkeypatch.setattr(identity, "process_started_at", lambda _pid: ("2026-02-01T00:00:00+00:00", ""))
    assert store.classify_session(session)["state"] == "pid_reused"


def test_recover_session_releases_claims_and_is_idempotent(store, monkeypatch):
    _start(store, "dead")
    store.claim("dead", "core/a.py")
    session = store._read_session("dead")
    session["process_identity"] = {
        "pid": 42, "pid_scope": "persistent_host",
        "process_started_at": "2026-01-01T00:00:00+00:00",
    }
    store._save_session(session)
    identity = importlib.import_module("session_process_identity")

    monkeypatch.setattr(identity, "process_started_at", lambda _pid: ("", "process_not_found"))
    preview = store.recover_session("dead", approved_by="user", apply=False)
    assert preview["would_recover"] == 1
    assert store.get_session("dead")["status"] == "active"
    applied = store.recover_session("dead", approved_by="user", apply=True)
    assert applied["recovered"] == ["dead"]
    assert store.get_session("dead")["status"] == "recovered"
    assert store.active_claims() == []
    assert store.recover_session("dead", approved_by="user", apply=True)["recovered"] == []


def test_omega_can_force_recover_unknown_session_without_killing(store):
    _start(store, "unknown")
    store.claim("unknown", "core/a.py")

    preview = store.recover_session(
        "unknown", approved_by="omega", apply=False, force=True,
    )
    assert preview["would_recover"] == 1
    assert preview["classification"]["state"] == "identity_unknown"

    applied = store.recover_session(
        "unknown", approved_by="omega", apply=True, force=True,
    )
    assert applied["recovered"] == ["unknown"]
    assert store.get_session("unknown")["recover_approved_by"] == "omega"
    assert store.active_claims() == []
