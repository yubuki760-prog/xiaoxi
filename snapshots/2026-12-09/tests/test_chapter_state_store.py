"""Task 5b：章节状态 CAS、fencing、候选提交与投影故障恢复。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from core.chapter_lifecycle import RevisionMismatchError, content_sha256
from core.chapter_state_store import (
    ChapterStateStore,
    EffectConflictError,
    ExternalModificationError,
    LeaseHeldError,
    ProjectionWriteError,
)


@pytest.fixture()
def store(tmp_path: Path) -> ChapterStateStore:
    return ChapterStateStore(tmp_path)


def _legacy(store: ChapterStateStore, number: int = 1, text: str = "旧正文"):
    return store.initialize_legacy(number, text)


def _running(store: ChapterStateStore, expected: int, token: str = "token-1"):
    return store.start_run(
        1, expected_version=expected, run_id="run-1", fencing_token=token,
        plan_revision=7, lease_seconds=60,
    )


def _candidate(store: ChapterStateStore, expected: int, text: str = "最佳候选稿"):
    return store.write_candidate(
        1, expected_version=expected, run_id="run-1",
        fencing_token="token-1", content=text,
    )


def test_commit_cas_effect_and_idempotent_replay(store: ChapterStateStore) -> None:
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version)

    committed = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed", score=90, effect_key="run-1:accepted",
        effect={"progress_add": 1, "chapter_card": True},
    )
    assert committed.version == candidate.version + 1
    assert committed.accepted_hash == candidate.candidate_hash
    assert committed.source_status == "accepted_ai"
    assert committed.effects["run-1:accepted"]["effect"]["progress_add"] == 1

    replay = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed", effect_key="run-1:accepted",
        effect={"progress_add": 1, "chapter_card": True},
    )
    assert replay.idempotent_replay is True
    assert replay.version == committed.version

    with pytest.raises(EffectConflictError):
        store.commit_candidate(
            1, expected_version=committed.version, run_id="run-1",
            fencing_token="token-1", content_hash=candidate.candidate_hash,
            effect_key="run-1:accepted", effect={"progress_add": 999},
        )


def test_second_accepted_revision_marks_derived_projections_stale_without_replaying_effects(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    first = _candidate(store, running.version, "第一版 accepted")
    accepted1 = store.commit_candidate(
        1, expected_version=first.version, run_id="run-1", fencing_token="token-1",
        content_hash=first.candidate_hash, quality_status="passed",
        effect_key="evt-1:accepted", effect={"progress_add": 1}, event_id="evt-1",
    )
    installed1 = store.install_projections(1, content_hash=accepted1.accepted_hash)
    running2 = store.start_run(
        1, expected_version=installed1.version, run_id="run-2", fencing_token="token-2",
        plan_revision=8, lease_seconds=60,
    )
    second = store.write_candidate(
        1, expected_version=running2.version, run_id="run-2", fencing_token="token-2",
        content="第二版局部精修",
    )
    accepted2 = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
        effect_key="evt-2:revision", effect={"progress_add": 1}, event_id="evt-2",
    )
    assert accepted2.previous_accepted_hash == accepted1.accepted_hash
    assert accepted2.accepted_hash != accepted1.accepted_hash
    assert accepted2.projection_status == "pending"
    assert accepted2.derived_projection_status == "stale"
    assert accepted2.derived_revision == 2
    targets = {item["target"]: item for item in accepted2.derived_invalidations}
    assert {"summary", "facts", "chapter_card", "vector_index", "foreshadow", "audit", "export"} <= set(targets)
    assert all(item["status"] == "pending" for item in targets.values())
    assert targets["summary"]["source_hash"] == accepted2.accepted_hash
    assert targets["summary"]["previous_source_hash"] == accepted1.accepted_hash
    assert accepted2.effects["evt-1:accepted"] == accepted1.effects["evt-1:accepted"]

    restored = ChapterStateStore(store.project_dir).load(1)
    assert restored.derived_projection_status == "stale"
    assert restored.derived_revision == 2

    installed2 = store.install_projections(1, content_hash=accepted2.accepted_hash)
    current = store.mark_derived_projections_current(
        1, content_hash=accepted2.accepted_hash,
        targets=["summary", "facts", "chapter_card", "vector_index", "foreshadow"],
        audit_status="current", export_status="pending",
    )
    assert current.derived_projection_status == "partial"
    assert {item["target"]: item["status"] for item in current.derived_invalidations}["export"] == "pending"
    assert installed2.projection_hash == accepted2.accepted_hash

    replay = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
        effect_key="evt-2:revision", effect={"progress_add": 1}, event_id="evt-2",
    )
    assert replay.idempotent_replay is True
    assert len(replay.processed_events) == 2


def test_summary_context_marks_stale_until_rebuilt_but_keeps_facts_visible(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    first = _candidate(store, running.version, "第一版")
    accepted1 = store.commit_candidate(
        1, expected_version=first.version, run_id="run-1", fencing_token="token-1",
        content_hash=first.candidate_hash, quality_status="passed",
    )
    store.install_projections(1, content_hash=accepted1.accepted_hash)
    running2 = store.start_run(
        1, expected_version=store.load(1).version, run_id="run-2", fencing_token="token-2",
        lease_seconds=60,
    )
    second = store.write_candidate(
        1, expected_version=running2.version, run_id="run-2", fencing_token="token-2",
        content="第二版",
    )
    accepted2 = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
    )
    stale_context = store.summary_context(1, {"chapter": 1, "summary": "旧摘要"})
    assert stale_context["summary"] == "旧摘要"
    assert stale_context["source_hash"] == accepted1.accepted_hash
    assert stale_context["accepted_hash"] == accepted2.accepted_hash
    assert stale_context["projection_status"] == "stale"
    assert stale_context["summary_usable_as_current"] is False
    store.mark_derived_projections_current(1, content_hash=accepted2.accepted_hash, targets=["summary"])
    rebuilt = store.summary_context(1, {"chapter": 1, "summary": "按新正文重建的摘要"})
    assert rebuilt["projection_status"] == "current"
    assert rebuilt["summary_usable_as_current"] is True
    assert rebuilt["source_hash"] == accepted2.accepted_hash
    after_summary = store.load(1)
    statuses = {item["target"]: item["status"] for item in after_summary.derived_invalidations}
    assert statuses["summary"] == "current"
    assert statuses["audit"] != "current"
    assert statuses["export"] != "current"
    assert after_summary.derived_projection_status == "partial"


def test_stale_expected_version_and_old_fencing_token_rejected(store: ChapterStateStore) -> None:
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version)
    with pytest.raises(RevisionMismatchError):
        store.commit_candidate(
            1, expected_version=running.version, run_id="run-1",
            fencing_token="token-1", content_hash=candidate.candidate_hash,
        )

    from datetime import datetime, timedelta

    store._clock = lambda: datetime.now().astimezone() + timedelta(seconds=120)
    store.start_run(
        1, expected_version=candidate.version, run_id="run-2",
        fencing_token="token-2", lease_seconds=60,
    )
    with pytest.raises(PermissionError):
        store.commit_candidate(
            1, expected_version=candidate.version + 1, run_id="run-1",
            fencing_token="token-1", content_hash=candidate.candidate_hash,
        )


def test_active_lease_blocks_takeover_but_expired_lease_allows(store: ChapterStateStore) -> None:
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    with pytest.raises(LeaseHeldError):
        store.start_run(
            1, expected_version=running.version, run_id="run-2",
            fencing_token="token-2", lease_seconds=60,
        )
    from datetime import datetime, timedelta

    store._clock = lambda: datetime.now().astimezone() + timedelta(seconds=120)
    store.start_run(
        1, expected_version=running.version, run_id="run-2",
        fencing_token="token-2", lease_seconds=60,
    )


def test_external_body_edit_is_preserved_and_not_overwritten(store: ChapterStateStore) -> None:
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "AI 新稿")
    body = store.layout.chapter_text_path(1)
    Path(body).write_text("用户在生成期间手改", encoding="utf-8")

    with pytest.raises(ExternalModificationError):
        store.commit_candidate(
            1, expected_version=candidate.version, run_id="run-1",
            fencing_token="token-1", content_hash=candidate.candidate_hash,
            quality_status="passed",
        )

    current = store.load(1)
    assert current.source_status == "locally_modified"
    assert current.recover_required is True
    assert Path(body).read_text(encoding="utf-8") == "用户在生成期间手改"
    conflicts = list((Path(store.chapter_system_dir(1)) / "conflicts").glob("*.md"))
    assert len(conflicts) == 1
    assert "用户在生成期间手改" in conflicts[0].read_text(encoding="utf-8")


def test_accepted_projection_repair_and_unknown_conflict_recovery(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧正文")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "正式 accepted 稿")
    committed = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )
    body = Path(store.layout.chapter_text_path(1))
    body.unlink()

    repaired = store.recover_chapter(1)
    assert repaired["action"] == "repaired"
    assert body.read_text(encoding="utf-8") == "正式 accepted 稿"
    assert Path(store.layout.manuscript_chapter_path(1)).read_text(encoding="utf-8") == "正式 accepted 稿"
    assert store.load(1).projection_hash == committed.accepted_hash

    body.write_text("恢复扫描前的未知外部修改", encoding="utf-8")
    result = store.recover_chapter(1)
    assert result["action"] == "recover_required"
    assert body.read_text(encoding="utf-8") == "恢复扫描前的未知外部修改"
    assert store.load(1).recover_required is True


def test_previous_accepted_version_backed_up_before_new_projection(store: ChapterStateStore) -> None:
    first = _legacy(store, text="第一版")
    run1 = _running(store, first.version)
    cand1 = _candidate(store, run1.version, "第一版 AI")
    accepted1 = store.commit_candidate(
        1, expected_version=cand1.version, run_id="run-1",
        fencing_token="token-1", content_hash=cand1.candidate_hash,
        quality_status="passed",
    )
    store.install_projections(1, content_hash=accepted1.accepted_hash)

    run2 = store.start_run(
        1, expected_version=store.load(1).version, run_id="run-2",
        fencing_token="token-2", lease_seconds=60,
    )
    cand2 = store.write_candidate(
        1, expected_version=run2.version, run_id="run-2",
        fencing_token="token-2", content="第二版 AI",
    )
    accepted2 = store.commit_candidate(
        1, expected_version=cand2.version, run_id="run-2",
        fencing_token="token-2", content_hash=cand2.candidate_hash,
        quality_status="passed",
    )
    store.install_projections(1, content_hash=accepted2.accepted_hash)
    archive = Path(store.layout.archive_dir(1))
    archived = "".join(path.read_text(encoding="utf-8") for path in archive.glob("*.md"))
    assert "第一版 AI" in archived


def test_corrupt_state_quarantined_checked_false_and_body_untouched(store: ChapterStateStore) -> None:
    legacy = _legacy(store)
    path = store.state_path(1)
    Path(path).write_text("{not-json", encoding="utf-8")
    result = store.load_checked(1)
    assert result.checked is False
    assert result.state is None
    assert list(Path(path).parent.glob("state.json.quarantine.*"))
    assert Path(store.layout.chapter_text_path(1)).read_text(encoding="utf-8") == "旧正文"
    assert legacy.accepted_hash == ""


def test_bom_legacy_migration_and_repeat_migration_idempotent(store: ChapterStateStore) -> None:
    body = Path(store.layout.chapter_text_path(2))
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_bytes(b"\xef\xbb\xbf\xe6\x97\xa7\xe7\xa8\xbf")
    first = store.migrate_existing_chapter(2)
    second = store.migrate_existing_chapter(2)
    assert first.source_status == "legacy_unverified"
    assert first.quality_status == "unverified"
    assert first.accepted_hash == ""
    assert first.current_content_sha256 == content_sha256("旧稿")
    assert second.version == first.version
    raw = Path(store.state_path(2)).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert json.loads(raw.decode("utf-8"))["chapter_num"] == 2


def test_projection_write_failure_marks_degraded_without_rollback(
    store: ChapterStateStore, monkeypatch: pytest.MonkeyPatch,
) -> None:
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version)
    committed = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )

    def fail_text(path, content, **kwargs):
        return False, "Windows sharing violation"

    monkeypatch.setattr("core.chapter_state_store.write_text_file", fail_text)
    with pytest.raises(ProjectionWriteError):
        store.install_projections(1, content_hash=committed.accepted_hash)
    current = store.load(1)
    assert current.accepted_hash == committed.accepted_hash
    assert current.projection_status == "degraded"
    assert current.recover_required is True
    assert current.degraded_reasons


@pytest.mark.parametrize("crash_point", [
    "after_candidate", "after_commit", "after_body", "after_mirror", "before_projection_state",
])
def test_real_process_crash_recovery_matrix(tmp_path: Path, crash_point: str) -> None:
    store = ChapterStateStore(tmp_path)
    _legacy(store, text="崩溃前旧正文")
    worker = r"""
import os, sys
from core.chapter_state_store import ChapterStateStore

point = sys.argv[2]
store = ChapterStateStore(sys.argv[1])
state = store.load(1)
run = store.start_run(
    1, expected_version=state.version, run_id="run-crash",
    fencing_token="fence-crash", lease_seconds=600,
)
candidate = store.write_candidate(
    1, expected_version=run.version, run_id="run-crash",
    fencing_token="fence-crash", content="崩溃后的正式候选",
)
if point == "after_candidate":
    os._exit(0)
committed = store.commit_candidate(
    1, expected_version=candidate.version, run_id="run-crash",
    fencing_token="fence-crash", content_hash=candidate.candidate_hash,
    quality_status="passed", effect_key="run-crash:accepted",
    effect={"progress_add": 1},
)
if point == "after_commit":
    os._exit(0)
if point in {"after_body", "after_mirror"}:
    original = store._write_body
    calls = {"n": 0}
    def crashing_write(path, content):
        original(path, content)
        calls["n"] += 1
        if (point == "after_body" and calls["n"] == 1) or (point == "after_mirror" and calls["n"] == 2):
            os._exit(0)
    store._write_body = crashing_write
if point == "before_projection_state":
    original_save = store._save_next_version
    def crashing_save(state):
        if state.projection_status == "current" and state.accepted_hash:
            os._exit(0)
        original_save(state)
    store._save_next_version = crashing_save
store.install_projections(1, content_hash=committed.accepted_hash, expected_version=committed.version)
"""
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root))
    proc = subprocess.run(
        [sys.executable, "-c", worker, str(tmp_path), crash_point],
        cwd=root, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr

    recovered = ChapterStateStore(tmp_path)
    result = recovered.recover_chapter(1)
    state = recovered.load(1)
    body = Path(recovered.layout.chapter_text_path(1)).read_text(encoding="utf-8")
    if crash_point == "after_candidate":
        assert result["action"] == "regenerate_required"
        assert state.accepted_hash == ""
        assert body == "崩溃前旧正文"
    else:
        assert result["action"] in {"repaired", "current"}, result
        assert state.accepted_hash == state.projection_hash
        assert body == "崩溃后的正式候选"
        assert Path(recovered.layout.manuscript_chapter_path(1)).read_text(
            encoding="utf-8"
        ) == "崩溃后的正式候选"
        assert state.effects["run-crash:accepted"]["effect"]["progress_add"] == 1


def test_duplicate_event_and_projection_do_not_duplicate_effects_or_backups(
    store: ChapterStateStore,
) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "事件幂等稿")
    kwargs = dict(
        chapter_num=1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed", effect_key="evt-1:accepted",
        effect={"progress_add": 1}, event_id="evt-1",
    )
    accepted = store.commit_candidate(**kwargs)
    replay = store.commit_candidate(**kwargs)
    assert replay.idempotent_replay is True
    assert replay.version == accepted.version
    assert replay.processed_events == {"evt-1": "evt-1:accepted"}

    first = store.install_projections(1, content_hash=accepted.accepted_hash)
    second = store.install_projections(1, content_hash=accepted.accepted_hash, expected_version=first.version)
    assert second.idempotent_replay is True
    assert second.version == first.version


def test_windows_locked_body_failure_keeps_old_file_and_marks_dirty(
    store: ChapterStateStore,
) -> None:
    legacy = _legacy(store, text="不能删除的旧正文")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "占用时不可覆盖")
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )
    body = Path(store.layout.chapter_text_path(1))
    with body.open("r+", encoding="utf-8") as locked:
        if os.name == "nt":
            import msvcrt

            locked.seek(0)
            msvcrt.locking(locked.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            if os.name == "nt":
                with pytest.raises(ProjectionWriteError):
                    store.install_projections(1, content_hash=accepted.accepted_hash)
        finally:
            if os.name == "nt":
                locked.seek(0)
                msvcrt.locking(locked.fileno(), msvcrt.LK_UNLCK, 1)
    if os.name != "nt":
        pytest.skip("Windows 占用替换语义仅在 win32 验收")
    assert body.exists()
    assert "不能删除的旧正文" in body.read_text(encoding="utf-8")
    state = store.load(1)
    assert state.accepted_hash == accepted.accepted_hash
    assert state.projection_status == "degraded"


def test_two_process_cas_only_one_commit_succeeds(tmp_path: Path) -> None:
    store = ChapterStateStore(tmp_path)
    legacy = _legacy(store)
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version)
    code = r"""
import json, sys
from core.chapter_state_store import ChapterStateStore
store = ChapterStateStore(sys.argv[1])
try:
    state = store.commit_candidate(
        1, expected_version=int(sys.argv[2]), run_id="run-1",
        fencing_token="token-1", content_hash=sys.argv[3],
        quality_status="passed", effect_key="run-1:accepted:" + sys.argv[4],
        effect={"worker": sys.argv[4]},
    )
    print(json.dumps({"ok": True, "version": state.version}))
except Exception as exc:
    print(json.dumps({"ok": False, "error": type(exc).__name__}))
"""
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root))
    results = []
    for worker in ("a", "b"):
        proc = subprocess.run(
            [sys.executable, "-c", code, str(tmp_path), str(candidate.version),
             candidate.candidate_hash, worker],
            cwd=root, env=env, capture_output=True, text=True, timeout=30, check=False,
        )
        assert proc.returncode == 0, proc.stderr
        results.append(json.loads(proc.stdout.strip().splitlines()[-1]))

    assert sum(1 for item in results if item["ok"]) == 1, results
    current = store.load(1)
    assert current.version == candidate.version + 1
    assert len(current.effects) == 1
