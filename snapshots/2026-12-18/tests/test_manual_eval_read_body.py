"""GI-223410 回归：_chapter_eval_read_body_resilient 的读取顺序与缺件语义（自 test_manual_chapter_evaluation 拆出）。"""
from __future__ import annotations


def _accepted_store(tmp_path):
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "旧正文")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="run-1", fencing_token="token-1",
        plan_revision=7, lease_seconds=60,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run-1",
        fencing_token="token-1", content="accepted 完整正文",
    )
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1", fencing_token="token-1",
        content_hash=candidate.candidate_hash, quality_status="passed", score=90,
        effect_key="run-1:accepted", effect={"progress_add": 1, "chapter_card": True},
    )
    return store


def _workspace_body(tmp_path):
    return tmp_path / "02_章节" / "第001章" / "正文.md"


def test_eval_read_body_falls_back_to_accepted_candidate(tmp_path):
    from core.ai_controller_chapter_actions_mixin import _chapter_eval_read_body_resilient

    _accepted_store(tmp_path)
    body = _workspace_body(tmp_path)
    if body.exists():
        body.unlink()

    content, err = _chapter_eval_read_body_resilient(str(tmp_path), 1)

    assert err == ""
    assert content == "accepted 完整正文"


def test_eval_read_body_prefers_workspace_body_when_present(tmp_path):
    from core.ai_controller_chapter_actions_mixin import _chapter_eval_read_body_resilient

    _accepted_store(tmp_path)
    body = _workspace_body(tmp_path)
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text("工作区最新正文", encoding="utf-8")

    content, err = _chapter_eval_read_body_resilient(str(tmp_path), 1)

    assert err == ""
    assert content == "工作区最新正文"


def test_eval_read_body_reports_missing_accepted_candidate(tmp_path):
    from core.ai_controller_chapter_actions_mixin import _chapter_eval_read_body_resilient

    store = _accepted_store(tmp_path)
    state = store.load(1)
    body = _workspace_body(tmp_path)
    if body.exists():
        body.unlink()
    candidate_file = store.candidate_path(1, state.accepted_hash)
    candidate_file.chmod(0o644)
    candidate_file.unlink()

    content, err = _chapter_eval_read_body_resilient(str(tmp_path), 1)

    assert content is None
    assert "accepted 候选缺失" in err
