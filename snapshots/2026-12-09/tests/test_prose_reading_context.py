"""阅读应用的作者指令、显式设置与精修候选上下文契约。"""

from core.prose_reading_app import ReadingApplicationService
from core.prose_reading_panel import ReadingPanel
from tests.test_prose_reading_app import FIRST_END, TEXT, _accepted_project, _action, _view


def _revision_model(calls):
    def model_call(messages, **kwargs):
        calls.append(messages[-1]["content"])
        return {"replacements": [{
            "start": 0, "end": FIRST_END,
            "original": TEXT[:FIRST_END], "replacement": "林远抬起头。",
        }]}
    return model_call


def _run_revision(root, calls, **settings):
    panel = ReadingPanel(TEXT, project_id="book", chapter=1)
    service = ReadingApplicationService(
        root, chapter=1, model_call=_revision_model(calls),
        rebuild_projections=False, **settings,
    )
    revise = _action(_view(panel), "revise")
    return service.dispatch(panel, revise["command_id"], revise["payload"])


def test_strong_absurd_revision_prompt_keeps_motives_reactions_and_consequences(tmp_path):
    _accepted_project(tmp_path)
    calls = []
    result = _run_revision(tmp_path, calls, settings={"comedy_archetype": "strong_absurd"})
    assert result["status"] == "revision_ready", result
    prompt = calls[0]
    assert "强者抽象剧情边界" in prompt
    assert "动机" in prompt and "实力规则" in prompt and "后果" in prompt
    assert "不得借文字精修删除或削弱" in prompt

    default_root = tmp_path / "default"
    default_root.mkdir()
    _accepted_project(default_root)
    default_calls = []
    default_result = _run_revision(
        default_root, default_calls, settings={"comedy_archetype": "natural"},
    )
    assert default_result["status"] == "revision_ready", default_result
    assert "强者抽象剧情边界" not in default_calls[0]


def test_reading_app_passes_explicit_settings_to_single_and_batch_cold_read(tmp_path):
    _accepted_project(tmp_path)
    calls = []

    def cold_read(request, **kwargs):
        calls.append((request, kwargs))
        return {"status": "no_findings", "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        settings={"comedy_archetype": "strong_absurd"}, rebuild_projections=False,
    )
    panel = ReadingPanel(TEXT, chapter=1)
    assert service._cold_read(panel, {})["status"] == "cold_read_completed"
    panel.view = {"batch": {"scope": [1]}}
    batch = service._confirm_batch(panel, {"payload": {"max_calls": 1, "batch_id": "batch-test"}})
    assert batch["status"] == "batch_completed"
    assert len(calls) == 2
    assert all(kwargs["settings"] is service.settings for _request, kwargs in calls)


def test_cold_read_requests_include_active_author_directives(tmp_path):
    from core.project_guidance_pack import record_author_directive
    from core.prose_author_directives import parse_author_directive

    _accepted_project(tmp_path)
    parsed = parse_author_directive("本章少用比喻，保留自然对话", current_chapter=1)
    assert parsed is not None
    assert record_author_directive(tmp_path, parsed.to_dict()) is not None
    calls = []

    def cold_read(request, **kwargs):
        calls.append(request)
        return {"findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read, rebuild_projections=False,
    )
    service._cold_read(ReadingPanel(TEXT, chapter=1), {})
    assert "少用比喻" in calls[0].author_directives
    assert "作者明确表达要求" in calls[0].author_directives

    other_root = tmp_path / "other"
    other_root.mkdir()
    _accepted_project(other_root)
    other_service = ReadingApplicationService(
        other_root, chapter=1, cold_read_call=cold_read, rebuild_projections=False,
    )
    other_service._cold_read(ReadingPanel(TEXT, chapter=1), {})
    assert calls[1].author_directives == ""


def test_revision_prompt_includes_active_author_directives(tmp_path):
    from core.project_guidance_pack import record_author_directive
    from core.prose_author_directives import parse_author_directive

    _accepted_project(tmp_path)
    parsed = parse_author_directive("本章少用比喻，保留自然对话", current_chapter=1)
    assert parsed is not None
    assert record_author_directive(tmp_path, parsed.to_dict()) is not None
    calls = []
    result = _run_revision(tmp_path, calls)
    assert result["status"] == "revision_ready", result
    assert "作者明确表达要求" in calls[0]
    assert "少用比喻" in calls[0]


def test_changed_author_directives_bypass_old_revision_candidate_cache(tmp_path):
    from core.project_guidance_pack import record_author_directive
    from core.prose_author_directives import parse_author_directive

    _accepted_project(tmp_path)
    calls = []
    first_parsed = parse_author_directive("本章少用比喻", current_chapter=1)
    assert first_parsed is not None
    record_author_directive(tmp_path, first_parsed.to_dict())
    first = _run_revision(tmp_path, calls)

    second_parsed = parse_author_directive("本章多用短句", current_chapter=1)
    assert second_parsed is not None
    record_author_directive(tmp_path, second_parsed.to_dict())
    second = _run_revision(tmp_path, calls)

    assert len(calls) == 2
    assert "少用比喻" in calls[0] and "多用短句" in calls[1]
    assert first["revision"]["idempotency_key"] != second["revision"]["idempotency_key"]


def test_same_context_revision_replay_still_reuses_candidate(tmp_path):
    _accepted_project(tmp_path)
    calls = []
    first = _run_revision(tmp_path, calls)
    second = _run_revision(tmp_path, calls)
    assert first["status"] == second["status"] == "revision_ready"
    assert second["idempotent_replay"] is True
    assert first["revision"]["idempotency_key"] == second["revision"]["idempotency_key"]
    assert len(calls) == 1
