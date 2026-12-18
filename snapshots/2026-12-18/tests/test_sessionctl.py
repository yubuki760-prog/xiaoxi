"""sessionctl：会话生命周期、claim、决策权威、CURRENT 与异常恢复测试。"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "sessionctl.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("tools_sessionctl", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ctl = _load_tool()


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    for name in ("core", "docs", "tools", "tests"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "docs" / "spec.md").write_text("spec-v1\n", encoding="utf-8")
    (root / "core" / "a.py").write_text("one\n", encoding="utf-8")
    return root


@pytest.fixture()
def store(tmp_path: Path, project: Path):
    return ctl.ControlStore(tmp_path / "control", project_root=project)


def _start(store, sid="session-a", task="task-1", **kwargs):
    values = dict(
        task=task,
        title="测试任务",
        role="worker",
        session_id=sid,
        spec="docs/spec.md",
        tasks=None,
        handoffs=[],
        next_action="下一步",
        base_snapshot=None,
        hash_paths=["docs/spec.md"],
    )
    values.update(kwargs)
    return store.start(**values)


def _old_time() -> str:
    return (datetime.now(UTC) - timedelta(hours=2)).isoformat()


def test_generated_session_id_sanitizes_task_characters(store):
    session = store.start(task="任务/\\:*?\"<>| 中文", next_action="安全")
    assert "/" not in session["session_id"] and "\\" not in session["session_id"]
    assert session["session_id"].startswith("task")
    assert store.get_session(session["session_id"])["task_id"] == "任务/\\:*?\"<>| 中文"


def test_corrupt_documents_degrades_status_and_doctor(store):
    _start(store)
    store.documents_path.write_text("{bad", encoding="utf-8")
    status = store.status(include_all=True)
    assert any(issue["type"] == "documents_corrupt" for issue in status["issues"])
    report = store.doctor()
    assert report["ok"] is False
    assert any("documents.json" in error for error in report["errors"])


def test_start_status_finish_and_duplicate_id(store):
    session = _start(store)
    assert session["status"] == "active"
    assert session["base_snapshot"].endswith(".json")
    assert session["base_hashes"]["docs/spec.md"]
    assert store.get_session("session-a")["next_action"] == "下一步"

    with pytest.raises(ctl.ControlError) as caught:
        _start(store)
    assert caught.value.code == ctl.EXIT_SESSION_NOT_FOUND

    finished = store.finish("session-a", next_action="已完成", breakpoint="test_output/bp.md")
    assert finished["status"] == "done"
    assert finished["next_action"] == "已完成"
    assert finished["breakpoint_path"] == "test_output/bp.md"
    assert store.status(include_all=False)["active"] == []


def test_block_waiting_and_external_states(store):
    _start(store)
    waiting = store.block("session-a", reason="等待选择", external=False)
    assert waiting["status"] == "waiting_user"
    external = store.block("session-a", reason="等待对方", external=True)
    assert external["status"] == "blocked_external"
    assert external["external_blockers"] == ["等待对方"]


def test_corrupt_session_is_isolated_not_deleted(store):
    _start(store, sid="broken")
    path = store.home / "sessions" / "broken.json"
    path.write_text("{not-json", encoding="utf-8")
    data = store.status(include_all=True)
    assert any(item["session_id"] == "broken" and item["status"] == "unknown"
               for item in data["sessions"])
    quarantined = list((store.home / "sessions" / "corrupted").glob("broken*.json"))
    assert len(quarantined) == 1
    assert quarantined[0].read_text(encoding="utf-8") == "{not-json"
    assert not path.exists()


@pytest.mark.parametrize("raw", ["../outside.py", "/absolute.py", "C:\\Windows\\x.py", "docs/../../x"])
def test_path_validation_rejects_absolute_and_escape(store, raw):
    with pytest.raises(ctl.ControlError) as caught:
        store.normalize_path(raw)
    assert caught.value.code == ctl.EXIT_BAD_ARGUMENT


def test_windows_case_and_directory_claim_overlap(store):
    _start(store, sid="a")
    _start(store, sid="b")
    claim = store.claim("a", "CORE", mode="dir_write")
    assert claim["path"] == "CORE" or claim["path"] == "core"
    assert store.claim("a", "core/a.py")["session_id"] == "a"

    with pytest.raises(ctl.ControlError) as caught:
        store.claim("b", "Core/A.PY")
    assert caught.value.code == ctl.EXIT_CLAIM_CONFLICT
    assert caught.value.details["owner"] == "a"


def test_coordination_files_cannot_be_plain_claimed(store):
    _start(store, sid="a")
    for path in ("test_output/session_control/CURRENT.md",
                 "test_output/session_control/decisions.jsonl"):
        with pytest.raises(ctl.ControlError) as caught:
            store.claim("a", path)
        assert caught.value.code == ctl.EXIT_BAD_ARGUMENT


def test_release_token_and_finish_release_all(store):
    _start(store, sid="a")
    claim = store.claim("a", "core/a.py")
    token = claim["token"]
    with pytest.raises(ctl.ControlError):
        store.release("a", "core/a.py", token="wrong")
    released = store.release("a", "core/a.py", token=token)
    assert released["status"] == "released"
    assert store.claim("a", "core/a.py")["generation"] == 2

    store.claim("a", "docs", mode="dir_write")
    store.finish("a", next_action="done")
    assert store.active_claims() == []
    _start(store, sid="b")
    assert store.claim("b", "docs/spec.md")["status"] == "active"


def test_doc_section_claims_allow_distinct_sections_and_release_correctly(store):
    _start(store, sid="a")
    _start(store, sid="b")
    first = store.claim("a", ".trae/specs/tasks.md", mode="doc_section", section="N1")
    second = store.claim("b", ".trae/specs/tasks.md", mode="doc_section", section="N2")
    assert first["section"] == "N1" and second["section"] == "N2"
    with pytest.raises(ctl.ControlError):
        store.claim("b", ".trae/specs/tasks.md", mode="doc_section", section="N1")
    released = store.release("a", ".trae/specs/tasks.md", token=first["token"])
    assert released["status"] == "released"
    events = [json.loads(line) for line in (store.home / "claim_events.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert [event["event"] for event in events] == ["claim", "claim", "release"]


def test_doc_section_override_and_reconcile_use_section_target(store, project):
    _start(store, sid="a")
    _start(store, sid="b")
    (project / ".trae" / "specs").mkdir(parents=True, exist_ok=True)
    (project / ".trae" / "specs" / "tasks.md").write_text("# tasks\n", encoding="utf-8")
    claim = store.claim("a", ".trae/specs/tasks.md", mode="doc_section", section="N1")
    store.reconcile("a", paths=[".trae/specs/tasks.md#N1"])
    overridden = store.override(".trae/specs/tasks.md#N1", "a", "b",
                                "section takeover", "omega")
    assert overridden["section"] == "N1"
    with pytest.raises(ctl.ControlError):
        store.release("a", ".trae/specs/tasks.md#N1", token=claim["token"])


def test_stale_heartbeat_never_auto_releases_and_override_audits(store):
    _start(store, sid="a")
    _start(store, sid="b")
    claim = store.claim("a", "core/a.py")
    session_path = store.home / "sessions" / "a.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))
    session["last_heartbeat_at"] = _old_time()
    session_path.write_text(json.dumps(session), encoding="utf-8")

    status = store.status(include_all=True)
    assert any(issue["type"] == "stale_pending_review" for issue in status["issues"])
    with pytest.raises(ctl.ControlError) as caught:
        store.claim("b", "core/a.py")
    assert caught.value.code == ctl.EXIT_CLAIM_CONFLICT

    overridden = store.override(
        path="core/a.py", old_session="a", new_session="b",
        reason="旧会话已由用户确认停止", approved_by="user",
    )
    assert overridden["generation"] == 2
    with pytest.raises(ctl.ControlError) as old:
        store.release("a", "core/a.py", token=claim["token"])
    assert old.value.code == ctl.EXIT_SESSION_NOT_FOUND
    assert store.claim("b", "core/a.py")["token"] == overridden["token"]
    audit = [json.loads(line) for line in (store.home / "overrides.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert audit[-1]["approved_by"] == "user"
    assert audit[-1]["old_session"] == "a"


def test_reconcile_distinguishes_self_other_unregistered_and_missing(store, project):
    _start(store, sid="a")
    _start(store, sid="b")
    store.claim("a", "core/a.py")
    (project / "core" / "a.py").write_text("two\n", encoding="utf-8")

    with pytest.raises(ctl.ControlError) as unreviewed:
        store.reconcile("a", paths=["core/a.py"])
    assert unreviewed.value.details["paths"]["core/a.py"]["status"] == "unreviewed_external_change"
    own = store.reconcile("a", paths=["core/a.py"], review_hashes=True)
    assert own["paths"]["core/a.py"]["status"] == "reconciled"
    assert own["llm_called"] is False
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("b", paths=["core/a.py"])
    assert caught.value.code == ctl.EXIT_CLAIM_CONFLICT
    assert caught.value.details["paths"]["core/a.py"]["status"] == "changed_by_other_session"

    _start(store, sid="c", hash_paths=["docs/unregistered.md"])
    (project / "docs" / "unregistered.md").write_text("new\n", encoding="utf-8")
    with pytest.raises(ctl.ControlError) as unknown:
        store.reconcile("c", paths=["docs/unregistered.md"])
    assert unknown.value.details["paths"]["docs/unregistered.md"]["status"] == "changed_without_registered_writer"
    unregistered = store.reconcile("c", paths=["docs/unregistered.md"], review_hashes=True)
    assert unregistered["paths"]["docs/unregistered.md"]["status"] == "reconciled"

    (project / "core" / "a.py").unlink()
    with pytest.raises(ctl.ControlError) as missing:
        store.reconcile("a", paths=["core/a.py"])
    assert missing.value.details["paths"]["core/a.py"]["status"] == "missing_or_deleted"


def test_reconcile_new_watched_file_is_not_baseline_missing(store, project):
    _start(store, sid="a")
    store.claim("a", "core/new_module.py")
    (project / "core" / "new_module.py").write_text("new\n", encoding="utf-8")
    with pytest.raises(ctl.ControlError):
        store.reconcile("a", paths=["core/new_module.py"])
    report = store.reconcile("a", paths=["core/new_module.py"], review_hashes=True)
    info = report["paths"]["core/new_module.py"]
    assert info["status"] == "reconciled"
    assert info["change_type"] == "added"


def test_reconcile_region_missing_new_file_reports_unborn_hash(store, project):
    _start(store, sid="a", role="omega")
    relative = "tests/regression_fingerprints/new_asset.json"
    store.claim("a", relative, mode="generated_assets")

    result = store.reconcile_region("a", relative, "generated_assets")

    assert result["reviewed_hash"] is None
    args = ctl.build_parser().parse_args([
        "--project-root", str(project), "reconcile-region",
        "--session", "a", "--path", relative, "--region", "generated_assets",
    ])
    assert ctl.execute_command(store, args) == 0


def test_reconcile_missing_base_snapshot_returns_5(store):
    _start(store, sid="a", base_snapshot="does-not-exist.json", hash_paths=[])
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("a", paths=["core/a.py"])
    assert caught.value.code == ctl.EXIT_BASELINE_MISSING


def test_decisions_supersede_and_documents_ignore_mtime(store, project):
    _start(store)
    first = store.decide(task="task-1", summary="采用轻量入口", topic="n1",
                         actor="user", spec="docs/spec.md")
    assert first["decision_id"]
    bound = store.documents["task-1"]
    assert bound["current_spec"] == "docs/spec.md"

    old_path = project / "docs" / "spec.md"
    os.utime(old_path, (time.time() + 10000, time.time() + 10000))
    assert store.document_authority("task-1", "spec", "docs/spec.md") == "current"

    second = store.decide(task="task-1", summary="改为另一口径", topic="n1",
                          actor="omega", supersedes=[first["decision_id"]],
                          spec="docs/spec.md")
    active = store.active_decisions("task-1")
    assert [item["decision_id"] for item in active] == [second["decision_id"]]
    assert store.document_authority("task-1", "spec", "docs/spec.md") == "current"


def test_conflicting_same_scope_decisions_are_visible_and_block_edit(store):
    _start(store)
    d1 = store.decide(task="task-1", summary="口径一", topic="order")
    d2 = store.decide(task="task-1", summary="口径二", topic="order")
    conflicts = store.authority_conflicts("task-1")
    assert len(conflicts) == 1
    assert {d1["decision_id"], d2["decision_id"]} == set(conflicts[0]["decision_ids"])

    guard = store.check_pre_edit("docs/spec.md", session_id="session-a")
    assert guard["blocked"] is True
    assert guard["exit_code"] == ctl.EXIT_AUTHORITY_CONFLICT

    store.decide(task="task-1", summary="Ω 统一口径", topic="order", actor="omega",
                 supersedes=[d1["decision_id"], d2["decision_id"]])
    assert store.authority_conflicts("task-1") == []


def test_decision_scope_conflicts_do_not_leak_across_disjoint_paths(store):
    _start(store)
    store.decide(task="task-1", summary="A 口径一", topic="order", scope_paths=["core/a.py"])
    store.decide(task="task-1", summary="B 口径二", topic="order", scope_paths=["core/b.py"])
    assert store.authority_conflicts("task-1", path="core/a.py") == []
    assert store.authority_conflicts("task-1") == []

    store.decide(task="task-1", summary="A 口径二", topic="order", scope_paths=["core/a.py"])
    conflicts = store.authority_conflicts("task-1", path="core/a.py")
    assert len(conflicts) == 1
    assert len(conflicts[0]["decision_ids"]) == 2
    assert store.authority_conflicts("task-1", path="core/b.py") == []


def test_authority_conflict_is_scoped_to_session_task(store):
    _start(store, sid="a", task="task-a")
    _start(store, sid="b", task="task-b")
    store.decide(task="task-a", summary="冲突一", topic="order")
    store.decide(task="task-a", summary="冲突二", topic="order")
    assert store.check_pre_edit("core/a.py", "a")["blocked"] is True
    assert store.check_pre_edit("core/a.py", "b")["blocked"] is False


def test_missing_project_root_is_argument_error(tmp_path):
    with pytest.raises(ctl.ControlError) as caught:
        ctl.ControlStore(tmp_path / "control", project_root=tmp_path / "absent")
    assert caught.value.code == ctl.EXIT_BAD_ARGUMENT


def test_current_revision_cas_and_concurrent_render(store):
    _start(store, sid="a")
    _start(store, sid="b")
    first = store.render()
    assert first["revision"] >= 1
    stale = first["revision"] - 1
    with pytest.raises(ctl.ControlError) as caught:
        store.render(expected_revision=stale)
    assert caught.value.code == ctl.EXIT_REVISION_CONFLICT

    with ThreadPoolExecutor(max_workers=6) as pool:
        revisions = list(pool.map(lambda _: store.render()["revision"], range(6)))
    assert len(set(revisions)) == 6
    current = json.loads((store.home / "current.json").read_text(encoding="utf-8"))
    md = (store.home / "CURRENT.md").read_text(encoding="utf-8")
    assert current["revision"] == max(revisions)
    assert f"revision: {current['revision']}" in md
    assert {item["session_id"] for item in current["sessions"]} >= {"a", "b"}


def test_corrupt_current_json_is_not_silently_overwritten(store):
    _start(store)
    path = store.home / "current.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ctl.ControlError) as caught:
        store.render()
    assert caught.value.code == ctl.EXIT_STORAGE
    assert path.read_text(encoding="utf-8") == "{broken"


def test_status_records_performance_without_llm(store):
    _start(store)
    store.status()
    metrics = [json.loads(line) for line in (store.home / "metrics.jsonl").read_text(
        encoding="utf-8").splitlines()]
    status_metric = [item for item in metrics if item["operation"] == "status"][-1]
    assert status_metric["llm_called"] is False
    assert status_metric["scanned_files"] == 1
    assert status_metric["elapsed_ms"] >= 0


def test_failed_render_keeps_old_markdown(store, project):
    _start(store)
    store.render()
    md_path = store.home / "CURRENT.md"
    json_path = store.home / "current.json"
    before_md = md_path.read_bytes()
    before_json = json_path.read_bytes()
    md_path.unlink()
    md_path.mkdir()
    with pytest.raises(ctl.ControlError) as caught:
        store.render()
    assert caught.value.code == ctl.EXIT_STORAGE
    assert md_path.is_dir()
    assert json_path.read_bytes() == before_json
    md_path.rmdir()
    md_path.write_bytes(before_md)


def test_privacy_rejects_secret_like_text_and_large_payload(store):
    with pytest.raises(ctl.ControlError) as caught:
        _start(store, next_action="Authorization: Bearer abcdefghijklmnop")
    assert caught.value.code == ctl.EXIT_BAD_ARGUMENT
    assert not (store.home / "sessions" / "session-a.json").exists()
    with pytest.raises(ctl.ControlError):
        _start(store, next_action="长" * 5000)


def test_audit_and_doctor(store):
    _start(store)
    report = store.doctor()
    assert report["ok"] is True
    audit = store.audit(task="task-1", session_id="session-a")
    assert audit["sessions"][0]["session_id"] == "session-a"
    assert audit["decisions"] == []


def test_cli_start_status_finish_exit_codes(tmp_path, project, monkeypatch):
    home = tmp_path / "cli-control"
    monkeypatch.setenv("XIAOXI_SESSION_CONTROL_HOME", str(home))
    code = ctl.main([
        "--project-root", str(project), "start", "--task", "cli-task",
        "--session-id", "cli-a", "--next", "continue",
    ])
    assert code == 0
    assert (home / "sessions" / "cli-a.json").is_file()
    assert ctl.main(["--project-root", str(project), "status", "--json"]) == 0
    code = ctl.main([
        "--project-root", str(project), "finish", "--session", "cli-a", "--next", "done",
    ])
    assert code == 0
