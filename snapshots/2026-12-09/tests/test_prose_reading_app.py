"""N6 应用服务：命令鉴权后真正执行候选、采纳、撤销和批量冷读。"""
import threading
from pathlib import Path

import pytest

from core.chapter_state_store import ChapterStateStore
from core.prose_reading_app import ReadingApplicationService
from core.prose_reading_panel import ReadingPanel, _all_commands

TEXT = "林远猛地抬头。他突然转身。三张工牌落在桌上。"
FIRST_END = TEXT.index("。") + 1


def _accepted_project(tmp_path: Path) -> None:
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, TEXT)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup",
        fencing_token="setup-token", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="setup",
        fencing_token="setup-token", content=TEXT,
    )
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup",
        fencing_token="setup-token", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=candidate.candidate_hash)


def _view(panel, revision=None):
    return panel.render(
        {"status": "ok", "evaluated": True, "findings": [{
            "id": "f1", "start": 0, "end": FIRST_END, "why": "重复动作", "confidence": "high",
        }]},
        revision=revision,
    )


def _action(view, name):
    return next(item for item in _all_commands(view).values() if item["action"] == name)


def test_revise_prepare_and_admit_then_adopt_and_revert(tmp_path):
    _accepted_project(tmp_path)
    calls = []

    def model_call(messages, **kwargs):
        calls.append((messages, kwargs))
        return {"replacements": [{
            "start": 0, "end": FIRST_END,
            "original": TEXT[:FIRST_END],
            "replacement": "林远抬起头。",
        }]}

    service = ReadingApplicationService(tmp_path, chapter=1, model_call=model_call,
                                        rebuild_projections=False)
    panel = ReadingPanel(TEXT, project_id="book", chapter=1)
    view = _view(panel)
    revise = _action(view, "revise")
    result = service.dispatch(panel, revise["command_id"], revise["payload"])
    assert result["status"] == "revision_ready", result
    assert result["revision"]["safe"] is True
    assert len(calls) == 1
    assert "三张工牌" in calls[0][0][0]["content"]

    view = _view(panel, result["revision"])
    adopt = _action(view, "adopt_revision")
    adopted = service.dispatch(panel, adopt["command_id"], adopt["payload"])
    assert adopted["status"] == "accepted", adopted
    assert store_text(tmp_path) == "林远抬起头。他突然转身。三张工牌落在桌上。"

    replay = service.dispatch(panel, adopt["command_id"], adopt["payload"])
    assert replay["idempotent_replay"] is True
    assert store_text(tmp_path) == "林远抬起头。他突然转身。三张工牌落在桌上。"

    view = _view(panel, {**result["revision"], "adopted": True,
                         "previous_accepted_hash": result["revision"]["base_hash"]})
    revert = _action(view, "revert_revision")
    reverted = service.dispatch(panel, revert["command_id"], revert["payload"])
    assert reverted["status"] == "reverted", reverted
    assert store_text(tmp_path) == TEXT


def store_text(root):
    return ChapterStateStore(root).authoritative_content(1)


def test_tampered_payload_and_stale_view_never_execute(tmp_path):
    _accepted_project(tmp_path)
    service = ReadingApplicationService(tmp_path, chapter=1, model_call=lambda *_a, **_k: pytest.fail("不应调用模型"))
    panel = ReadingPanel(TEXT, chapter=1)
    view = _view(panel)
    revise = _action(view, "revise")
    tampered = dict(revise["payload"], start=1)
    assert service.dispatch(panel, revise["command_id"], tampered)["reason"] == "invalid_payload"
    assert service.dispatch(panel, "unknown", {})["reason"] == "unknown_command"
    panel.render({"status": "timeout", "evaluated": False, "reason": "model_timeout"})
    assert service.dispatch(panel, revise["command_id"], revise["payload"])["reason"] == "action_unavailable"


def test_model_failure_keeps_original_and_reports_not_evaluated(tmp_path):
    _accepted_project(tmp_path)

    def fail(*_args, **_kwargs):
        raise TimeoutError("timeout")

    service = ReadingApplicationService(tmp_path, chapter=1, model_call=fail)
    panel = ReadingPanel(TEXT, chapter=1)
    view = _view(panel)
    revise = _action(view, "revise")
    result = service.dispatch(panel, revise["command_id"], revise["payload"])
    assert result["status"] == "revision_failed"
    assert result["error_type"] == "TimeoutError"
    assert store_text(tmp_path) == TEXT
    assert not list((tmp_path / "02_章节" / "第001章" / "system" / "revision_reports").glob("*.json"))


def test_adopt_and_revert_replay_after_service_restart_are_idempotent(tmp_path):
    _accepted_project(tmp_path)
    first = ReadingApplicationService(tmp_path, chapter=1, rebuild_projections=False,
                                      model_call=lambda *_a, **_k: {
        "replacements": [{"start": 0, "end": FIRST_END, "replacement": "林远抬起头。"}],
    })
    panel = ReadingPanel(TEXT, chapter=1)
    revise = _action(_view(panel), "revise")
    ready = first.dispatch(panel, revise["command_id"], revise["payload"])
    revision = ready["revision"]
    adopt = _action(_view(panel, revision), "adopt_revision")
    assert first.dispatch(panel, adopt["command_id"], adopt["payload"])["status"] == "accepted"

    reopened = ReadingApplicationService(tmp_path, chapter=1, rebuild_projections=False)
    replay = reopened.dispatch(panel, adopt["command_id"], adopt["payload"])
    assert replay["status"] == "accepted" and replay["idempotent_replay"] is True

    revert = _action(_view(panel, {**revision, "adopted": True,
                                  "previous_accepted_hash": revision["base_hash"]}), "revert_revision")
    assert reopened.dispatch(panel, revert["command_id"], revert["payload"])["status"] == "reverted"
    reverted_again = ReadingApplicationService(tmp_path, chapter=1, rebuild_projections=False).dispatch(
        panel, revert["command_id"], revert["payload"],
    )
    assert reverted_again["status"] == "reverted" and reverted_again["idempotent_replay"] is True
    assert store_text(tmp_path) == TEXT


def test_external_body_change_blocks_adoption(tmp_path):
    _accepted_project(tmp_path)
    service = ReadingApplicationService(tmp_path, chapter=1, model_call=lambda *_a, **_k: {
        "replacements": [{"start": 0, "end": FIRST_END, "replacement": "林远抬起头。"}],
    })
    panel = ReadingPanel(TEXT, chapter=1)
    revise = _action(_view(panel), "revise")
    ready = service.dispatch(panel, revise["command_id"], revise["payload"])
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.write_text("作者另外手改了正文，内容完全不同。", encoding="utf-8")
    adopt = _action(_view(panel, ready["revision"]), "adopt_revision")
    result = service.dispatch(panel, adopt["command_id"], adopt["payload"])
    assert result["status"] == "conflict"
    assert result["reason"] == "revision_conflict"
    assert "重新生成 diff" in result["message"]


def test_remember_choice_requires_explicit_opt_in_and_learning_setting(tmp_path):
    _accepted_project(tmp_path)
    report = {
        "idempotency_key": "remember-1", "candidate_hash": "hash", "base_hash": "base",
        "safe": True, "spans": [{"original": "重复表达", "replacement": "简洁表达"}],
    }
    service = ReadingApplicationService(tmp_path, chapter=1, settings={"project_learning": True}, remember=True)
    assert service._remember_choice(report) is not None
    disabled = ReadingApplicationService(tmp_path, chapter=1, settings={"project_learning": False}, remember=True)
    assert disabled._remember_choice(report) is None
    not_requested = ReadingApplicationService(tmp_path, chapter=1, settings={"project_learning": True})
    assert not_requested._remember_choice(report) is None


def test_batch_executes_only_confirmed_scope_and_stops(tmp_path):
    _accepted_project(tmp_path)
    requests = []

    def cold_read(request, **kwargs):
        requests.append(request.chapter)
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        chapter_texts={1: TEXT, 2: "第二章正文。", 3: "第三章正文。"},
    )
    panel = ReadingPanel(TEXT, chapter=1)
    batch = {"batch_id": "b1", "chapters": [1, 2, 3], "max_calls": 3,
             "running": False, "confirmed": False}
    view = panel.render(None, batch=batch)
    confirm = _action(view, "confirm_batch")
    result = service.dispatch(panel, confirm["command_id"], confirm["payload"])
    assert result["status"] == "batch_completed"
    assert requests == [1, 2, 3]
    assert result["completed"] == 3
    assert "b1" not in service._stop_events

    stop_view = panel.render(None, batch={**batch, "confirmed": True, "running": True})
    stop = _action(stop_view, "stop_batch")
    stopped = service.dispatch(panel, stop["command_id"], stop["payload"])
    assert stopped["status"] == "stop_requested"


def test_stop_during_inflight_chapter_skips_remaining_scope(tmp_path):
    _accepted_project(tmp_path)
    entered = threading.Event()
    release = threading.Event()
    requested: list[int] = []

    def cold_read(request, **kwargs):
        requested.append(request.chapter)
        if request.chapter == 1:
            entered.set()
            assert release.wait(timeout=3)
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        chapter_texts={1: TEXT, 2: "第二章正文。", 3: "第三章正文。"},
    )
    panel = ReadingPanel(TEXT, chapter=1)
    batch = {"batch_id": "b-midstop", "chapters": [1, 2, 3], "max_calls": 3,
             "running": False, "confirmed": False}
    confirmation = panel.render(None, batch=batch)
    confirm = _action(confirmation, "confirm_batch")
    worker_panel = ReadingPanel(TEXT, chapter=1)
    worker_panel.view = confirmation
    outcome: list[dict] = []
    worker = threading.Thread(
        target=lambda: outcome.append(service.dispatch(
            worker_panel, confirm["command_id"], confirm["payload"],
        )),
    )
    try:
        worker.start()
        assert entered.wait(timeout=1)
        running = panel.render(None, batch={**batch, "confirmed": True, "running": True})
        stop = _action(running, "stop_batch")
        stopped = service.dispatch(panel, stop["command_id"], stop["payload"])
        assert stopped["status"] == "stop_requested"
        assert "下一章开始前" in stopped["message"]
    finally:
        release.set()
        worker.join(timeout=3)
    assert not worker.is_alive()
    assert outcome[0]["status"] == "batch_stopped"
    assert outcome[0]["completed"] == 1
    assert requested == [1]
    assert panel.text == TEXT
