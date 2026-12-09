"""独立复核发现的恢复、哈希、权限与定向删除回归。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ctl = _load("sessionctl_review_regression", "tools/sessionctl.py")
fingerprints = _load("fingerprint_review_regression", "tools/regression_fingerprint_store.py")


@pytest.fixture()
def store(tmp_path):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "core/a.py").write_text("one\n", encoding="utf-8")
    return ctl.ControlStore(tmp_path / "control", project_root=root)


def _start(store, sid):
    store.start(task="review", session_id=sid, next_action="test")


def test_terminal_session_without_claim_is_blocked(store):
    _start(store, "old")
    store.finish("old", next_action="done")
    decision = store.check_pre_edit("core/a.py", "old")
    assert decision["blocked"] is True
    assert "SESSION-TERMINAL" in decision["lines"][0]


def test_file_claim_hash_drift_blocks_until_explicit_review(store):
    _start(store, "a")
    store.claim("a", "core/a.py")
    (store.root / "core/a.py").write_text("external\n", encoding="utf-8")
    blocked = store.check_pre_edit("core/a.py", "a")
    assert blocked["blocked"] is True
    assert "HASH-DRIFT" in blocked["lines"][0]
    store.reconcile_region("a", "core/a.py", "")
    assert store.check_pre_edit("core/a.py", "a")["blocked"] is False


def test_recover_requires_hash_review_before_release(store, monkeypatch):
    _start(store, "dead")
    store.claim("dead", "core/a.py")
    (store.root / "core/a.py").write_text("unknown\n", encoding="utf-8")
    session = store.get_session("dead")
    session["process_identity"] = {
        "pid": 42, "pid_scope": "persistent_host",
        "process_started_at": "2026-01-01T00:00:00+00:00",
    }
    store._save_session(session)
    import session_process_identity as identity
    monkeypatch.setattr(identity, "process_started_at", lambda _pid: ("", "process_not_found"))
    report = store.recover_session("dead", approved_by="user", apply=True)
    assert report.get("blocked") is True
    assert report.get("requires_reconcile") is True
    assert store.get_session("dead")["status"] == "active"
    assert len(store.active_claims()) == 1


def test_actor_session_cannot_supersede_global_critical(store):
    _start(store, "owner")
    decision = store.decide(task="g", summary="critical", scope="global",
                            priority="critical", owner_session="owner", actor="user")
    with pytest.raises(ctl.ControlError):
        store.decide(task="g", summary="takeover", scope="global", priority="critical",
                     actor="session", supersedes=[decision["decision_id"]])


def test_actor_session_cannot_supersede_global_with_task_decision(store):
    _start(store, "owner")
    decision = store.decide(task="g", summary="global", scope="global",
                            priority="high", owner_session="owner", actor="user")
    with pytest.raises(ctl.ControlError):
        store.decide(task="other", summary="ordinary takeover", actor="session",
                     supersedes=[decision["decision_id"]])
    assert store.global_priority("core/a.py", "other") is None
    rows = store.read_jsonl(store.decisions_path)
    assert rows[-1]["decision_id"] == decision["decision_id"]
    assert "superseded_at" not in rows[-1] and rows[-1]["status"] == "active"


def test_reviewed_unowned_hash_blocks_later_external_change(store):
    _start(store, "reviewer")
    report = store.reconcile("reviewer", paths=["core/a.py"], review_hashes=True)
    assert report["paths"]["core/a.py"]["status"] == "reconciled"
    (store.root / "core/a.py").write_text("changed after review\n", encoding="utf-8")
    blocked = store.check_pre_edit("core/a.py", "reviewer")
    assert blocked["blocked"] is True
    assert "HASH-DRIFT" in blocked["lines"][0]


def test_r5_targeted_update_keeps_unselected_evaporation(store, tmp_path):
    directory = tmp_path / "fps"
    directory.mkdir()
    path = directory / "test_a.json"
    path.write_text(json.dumps({"schema_version": 2, "fingerprints": {
        "tests/test_a.py": {"md5": "a"}, "tests/deleted_unselected.py": {"md5": "b"},
    }}), encoding="utf-8")
    payload = {"fingerprints": {"tests/test_a.py": {"md5": "new-a"}}}
    fingerprints.save_shards(payload, directory, tmp_path, {"tests/test_a.py"})
    merged = json.loads(path.read_text(encoding="utf-8"))["fingerprints"]
    assert "tests/deleted_unselected.py" in merged
    report = fingerprints.save_shards(
        payload, directory, tmp_path, {"tests/test_a.py"}, confirm_deletions=True,
    )
    assert report["deleted"] == []
    merged = json.loads(path.read_text(encoding="utf-8"))["fingerprints"]
    assert "tests/deleted_unselected.py" in merged


def test_r5_confirm_deletions_never_removes_unselected_evaporation(tmp_path):
    directory = tmp_path / "fps"
    directory.mkdir()
    path = directory / "test_a.json"
    path.write_text(json.dumps({"schema_version": 2, "fingerprints": {
        "tests/test_a.py": {"md5": "old-a"},
        "tests/deleted_selected.py": {"md5": "old-selected"},
        "tests/deleted_unselected.py": {"md5": "old-unselected"},
    }}), encoding="utf-8")
    payload = {"fingerprints": {"tests/test_a.py": {"md5": "new-a"}}}
    report = fingerprints.save_shards(
        payload, directory, tmp_path, {"tests/test_a.py", "tests/deleted_selected.py"},
        confirm_deletions=True,
    )
    merged = json.loads(path.read_text(encoding="utf-8"))["fingerprints"]
    assert "tests/deleted_selected.py" not in merged
    assert "tests/deleted_unselected.py" in merged
    assert report["deleted"] == ["tests/deleted_selected.py"]
    assert report["preserved_evaporated"] == ["tests/deleted_unselected.py"]


def test_r5_full_update_enumerates_and_removes_orphan_group(tmp_path):
    directory = tmp_path / "fps"
    directory.mkdir()
    orphan = directory / "test_gone.json"
    orphan.write_text(json.dumps({"schema_version": 2, "fingerprints": {
        "tests/test_gone.py": {"md5": "old"},
    }}), encoding="utf-8")
    report = fingerprints.save_shards(
        {"fingerprints": {}}, directory, tmp_path, confirm_deletions=True,
    )
    assert not orphan.exists()
    assert report["deleted"] == ["tests/test_gone.py"]


def test_reconcile_review_hashes_updates_only_own_active_claim(store):
    _start(store, "a")
    store.claim("a", "core/a.py")
    (store.root / "core/a.py").write_text("reviewed\n", encoding="utf-8")
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("a", paths=["core/a.py"])
    info = caught.value.details["paths"]["core/a.py"]
    assert info["status"] == "unreviewed_external_change"
    assert info["blocking"] is True
    assert store.active_claims()[0]["reviewed_hash"] != info["current_hash"]

    report = store.reconcile("a", paths=["core/a.py"], review_hashes=True)
    info = report["paths"]["core/a.py"]
    assert info["status"] == "reconciled"
    assert info["reviewed"] is True
    assert store.active_claims()[0]["reviewed_hash"] == info["current_hash"]
    assert store.check_pre_edit("core/a.py", "a")["blocked"] is False


def test_review_hashes_cannot_whitewash_other_sessions_change(store):
    _start(store, "a")
    _start(store, "b")
    original = store.claim("a", "core/a.py")
    (store.root / "core/a.py").write_text("external\n", encoding="utf-8")
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("b", paths=["core/a.py"], review_hashes=True)
    assert caught.value.code == ctl.EXIT_CLAIM_CONFLICT
    assert store._read_claim_file("core/a.py").get("reviewed_hash") == original["reviewed_hash"]


def test_unknown_unowned_change_blocks_until_explicit_review(store):
    _start(store, "a")
    (store.root / "core/a.py").write_text("unknown\n", encoding="utf-8")
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("a", paths=["core/a.py"])
    assert caught.value.details["paths"]["core/a.py"]["status"] == "changed_without_registered_writer"
    report = store.reconcile("a", paths=["core/a.py"], review_hashes=True)
    assert report["paths"]["core/a.py"]["status"] == "reconciled"
    assert store.get_session("a")["reviewed_hashes"]["core/a.py"]


def test_review_hashes_cannot_accept_delete_as_none(store):
    _start(store, "a")
    store.claim("a", "core/a.py")
    (store.root / "core/a.py").unlink()
    with pytest.raises(ctl.ControlError):
        store.reconcile("a", paths=["core/a.py"], review_hashes=True)
    claim = store.active_claims()[0]
    assert claim["reviewed_hash"] is not None
    assert store.check_pre_edit("core/a.py", "a")["blocked"] is True


def test_reviewed_unowned_new_file_cannot_be_deleted_and_reconciled_to_none(store):
    _start(store, "a")
    target = store.root / "core/new_unowned.py"
    target.write_text("new\n", encoding="utf-8")
    store.reconcile("a", paths=["core/new_unowned.py"], review_hashes=True)
    reviewed = store.get_session("a")["reviewed_hashes"]["core/new_unowned.py"]
    target.unlink()
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("a", paths=["core/new_unowned.py"], review_hashes=True)
    assert caught.value.details["paths"]["core/new_unowned.py"]["status"] == "missing_or_deleted"
    assert store.get_session("a")["reviewed_hashes"]["core/new_unowned.py"] == reviewed


def test_code_region_reclaim_is_idempotent_and_keeps_generation(store):
    (store.root / "core/sample.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
    _start(store, "a")
    first = store.claim("a", "core/sample.py", mode="code_region", section="alpha")
    second = store.claim("a", "core/sample.py", mode="code_region", section="alpha")
    assert second["token"] == first["token"]
    assert second["generation"] == first["generation"] == 1
    assert len(store.active_claims()) == 1


def test_missing_start_time_with_pid_not_found_is_unknown_not_dead(store, monkeypatch):
    import session_process_identity as identity

    _start(store, "a")
    session = store.get_session("a")
    session["process_identity"] = {"pid": 42, "pid_scope": "persistent_host"}
    monkeypatch.setattr(identity, "process_started_at", lambda _pid: ("", "process_not_found"))
    result = identity.classify(session)
    assert result["state"] == "identity_unknown"
    assert result["recoverable"] is False


def test_register_persistent_host_records_started_identity(store):
    import os

    _start(store, "a")
    session = store.register_host("a", os.getpid())
    identity_data = session["process_identity"]
    assert identity_data["pid_scope"] == "persistent_host"
    assert identity_data["pid"] == os.getpid()
    assert "process_started_at" in identity_data
    assert "host" in identity_data
