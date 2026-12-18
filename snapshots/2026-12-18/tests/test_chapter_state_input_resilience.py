"""P352：合法 JSON 坏状态、候选 hash 与恢复扫描必须 fail-closed 且隔离证据。"""

import json

import pytest

from core.chapter_lifecycle import ChapterState
from core.chapter_state_store import CandidateNotFoundError, ChapterStateStore, StateUnavailableError


def _store(tmp_path):
    store = ChapterStateStore(tmp_path, log_callback=lambda *a, **k: None)
    state = ChapterState.legacy(1, "旧正文") if hasattr(ChapterState, "legacy") else ChapterState(
        chapter_num=1, source_status="legacy_unverified", quality_status="unverified",
    )
    state.chapter_num = 1
    store._write_state(state)
    return store


def test_semantically_invalid_state_is_quarantined_not_raw_value_error(tmp_path):
    store = _store(tmp_path)
    path = store.state_path(1)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["quality_status"] = "not-a-real-status"
    path.write_text(json.dumps(payload), encoding="utf-8")

    checked = store.load_checked(1)
    assert checked.checked is False
    assert checked.state is None
    assert list(path.parent.glob("state.json.quarantine.*"))
    with pytest.raises(StateUnavailableError):
        store.load(1)


def test_state_for_other_chapter_is_rejected_as_unavailable(tmp_path):
    store = _store(tmp_path)
    path = store.state_path(1)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["chapter_num"] = 2
    path.write_text(json.dumps(payload), encoding="utf-8")
    checked = store.load_checked(1)
    assert checked.checked is False


def test_candidate_path_rejects_path_traversal_and_non_hash(tmp_path):
    store = _store(tmp_path)
    for bad in ("../../etc/passwd", "", "a/b", "x" * 63):
        with pytest.raises(CandidateNotFoundError):
            store.candidate_path(1, bad)


def test_authoritative_content_missing_or_bad_accepted_hash_fails_closed(tmp_path):
    store = _store(tmp_path)
    state = store.load(1)
    state.accepted_hash = "../escape"
    state.source_status = "accepted_ai"
    store._write_state(state)
    with pytest.raises(CandidateNotFoundError):
        store.authoritative_content(1)


def test_recover_all_continues_after_one_bad_chapter(tmp_path, monkeypatch):
    store = _store(tmp_path)
    for number in (1, 2):
        chapter_dir = tmp_path / "02_章节" / f"第{number:03d}章" / "system"
        chapter_dir.mkdir(parents=True, exist_ok=True)
        (chapter_dir / "state.json").write_text("{}", encoding="utf-8")

    def recover(number):
        if number == 1:
            raise StateUnavailableError("bad one")
        return {"status": "ok"}

    monkeypatch.setattr(store, "recover_chapter", recover)
    results = store.recover_all()
    assert [row["chapter"] for row in results] == [1, 2]
    assert results[0]["status"] == "state_unavailable"
    assert results[1]["status"] == "ok"
