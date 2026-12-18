"""写作授权在 BookRun 与章节应用服务入口的集成回归。"""

from __future__ import annotations

from types import SimpleNamespace

from core.writing_authorization import grant
from tests.test_writing_authorization import _psm


def test_bookrun_invalid_outline_never_enters_generation_or_degradation(tmp_path, monkeypatch):
    from core.book_run_adapter import ActiveChainBookAdapter

    monkeypatch.setattr("core.chapter_persistence_subscriber.replay_dirty_compensations", lambda _path: None)
    psm = _psm()
    controller = SimpleNamespace(
        project_state=psm,
        outline_manager=SimpleNamespace(get_outline=lambda _task_id: {"chapters": []}),
        chapter_generator=SimpleNamespace(calls=0),
    )
    adapter = object.__new__(ActiveChainBookAdapter)
    adapter.controller = controller
    adapter.task_plan = {"task_id": "t1", "project_dir": str(tmp_path)}
    adapter.project_dir = tmp_path
    adapter._existing_user_or_legacy = lambda _run, _chapter: None
    result = adapter.generate_chapter({"run_id": "run-1", "task_id": "t1"}, 1)
    assert result["success"] is False
    assert result["status"] == "outline_invalid"
    assert result["s1_eligible"] is False
    assert result["s2_eligible"] is False
    assert controller.chapter_generator.calls == 0


def test_chapter_application_service_blocks_direct_call_before_generation(tmp_path):
    from core.chapter_application_service import ChapterApplicationService

    psm = _psm()
    controller = SimpleNamespace(
        project_state=psm,
        outline_manager=SimpleNamespace(get_outline=lambda _task_id: {"chapters": []}),
        chapter_generator=SimpleNamespace(calls=0),
    )
    plan = {"task_id": "t1", "project_dir": str(tmp_path)}
    grant(plan, "autonomous_run", run_id="run-direct")
    service = ChapterApplicationService(controller, plan)
    result = service.generate_chapter(1)
    payload = result.as_action_result()
    assert payload["action"] == "chat"
    assert payload["result"]["status"] == "outline_invalid"
    assert payload["result"]["success"] is False
    assert controller.chapter_generator.calls == 0

def test_outline_confirmation_write_failure_is_not_success(tmp_path):
    from core.outline_confirmation_mixin import OutlineConfirmationMixin

    def fail_write(*_args, **_kwargs):
        raise OSError("disk full")

    outline_path = tmp_path / "machine_outline.json"
    outline_path.write_text("{}", encoding="utf-8")
    owner = SimpleNamespace(
        get_outline=lambda _task_id: {"chapters": [{"title": "第一章"}]},
        _machine_outline_path=lambda _task_id: str(outline_path),
        is_empty_outline=lambda _outline: False,
        _atomic_write_json=fail_write,
        _log=lambda *_args, **_kwargs: None,
        _emit_event=lambda *_args, **_kwargs: None,
    )
    result = OutlineConfirmationMixin.confirm_outline(owner, "t1")
    assert result["success"] is False
    assert "写回失败" in result["error"]
