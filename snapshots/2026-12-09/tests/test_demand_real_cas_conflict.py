"""R2 回归拆分：真实字数 consume 的 CAS 冲突。"""

from pathlib import Path

import pytest

from core.demand_action_store import DemandActionStore
from core.demand_application_service import DemandApplicationService


def test_real_word_count_consume_preserves_cas_conflict_for_single_and_combined(
    tmp_path: Path, monkeypatch,
) -> None:
    from types import SimpleNamespace

    from core.ai_controller_demand_helpers import (
        _combined_demand_handlers,
        _dispatch_single_demand,
    )
    from core.plan_manifest import RevisionConflictError
    from core.plan_revision_service import PlanRevisionService
    from core.user_demand_models import ParsedDemand

    task_plan = {"project_dir": str(tmp_path), "total_word_count": 200000}
    planner = SimpleNamespace(get_plan=lambda task_id: task_plan)
    from core.ai_controller_demand_helpers import _word_count_target_consume

    controller = SimpleNamespace(
        current_task_id="task-1", task_planner=planner,
        _log=lambda *args, **kwargs: None,
        _word_count_target_consume=lambda demand: _word_count_target_consume(controller, demand),
    )

    def conflict(self, **_kwargs):
        raise RevisionConflictError(3, 7, "task-1")

    monkeypatch.setattr(PlanRevisionService, "change_total_words", conflict)
    monkeypatch.setattr(
        PlanRevisionService, "initialize",
        lambda self, **kwargs: {"revision": 1, "values": {}},
    )
    parsed = ParsedDemand(demand_id="d-real-cas", target_word_count=300000)
    handled, response = _dispatch_single_demand(
        controller, "改30万字", parsed, "word_count_target",
    )
    assert handled is True
    assert response["status"] == "conflict"
    assert response["expected_revision"] == 3
    assert response["current_revision"] == 7
    assert response["reload_required"] is True

    handlers = _combined_demand_handlers(controller, "改30万字", parsed)
    with pytest.raises(RevisionConflictError):
        handlers["word_count_target"]({"target": 300000, "_demand_id": parsed.demand_id})


def test_parse_warnings_are_persisted_and_visible(tmp_path: Path) -> None:
    from core.demand_action_store import DemandActionStore

    store = DemandActionStore(tmp_path)
    warnings = [{"type": "needs_clarification", "message": "未说明目标章节", "status": "pending"}]
    store.record_parse_warnings(
        demand_id="d-parse", warnings=warnings, parse_path="deterministic_semantic_hybrid",
        ingress_message_id="msg-parse",
    )
    record = store.get_parse_warnings("d-parse")
    assert record["warnings"] == warnings
    assert record["parse_path"] == "deterministic_semantic_hybrid"
    assert record["ingress_message_id"] == "msg-parse"
    assert store.get_parse_warnings("missing") is None


def test_generation_effect_reconciles_accepted_without_repeating(tmp_path: Path) -> None:
    store = DemandActionStore(tmp_path)
    store.ensure_demand(
        demand_id="d1", request_hash="h",
        actions=[{"action_id": "gen-1", "type": "generate", "effect_key": "run-1"}],
    )
    service = DemandApplicationService(str(tmp_path), {})
    accepted = {
        "quality_status": "passed", "source_status": "accepted_ai",
        "content_hash": "abc", "run_id": "run-1",
    }
    result = service.reconcile_generation("d1", "gen-1", accepted)

    assert result["status"] == "done"
    assert result["result"]["reconciled_from_chapter"] is True
    again = service.reconcile_generation("d1", "gen-1", None)
    assert again["status"] == "done"


def test_committed_plan_effect_reconciles_after_lost_response(tmp_path: Path) -> None:
    from core.plan_manifest import PlanManifestStore

    manifest_store = PlanManifestStore(tmp_path)
    manifest_store.create(
        task_id="t1", values={"total_word_count": 300000, "words_per_chapter": 10000, "total_chapters": 30},
        sources={},
    )
    effect = {"demand_id": "d1", "target": 300000}
    manifest_store.apply_effect(
        expected_revision=1, effect_key="d1:a1:change_words", effect=effect,
        values={"total_word_count": 300000, "words_per_chapter": 10000, "total_chapters": 30},
    )
    store = DemandActionStore(tmp_path)
    store.ensure_demand(
        demand_id="d1", request_hash="h",
        actions=[{"action_id": "a1", "type": "change_words", "effect_key": "d1:a1:change_words"}],
    )
    calls = []

    def resolver(action):
        manifest = manifest_store.load() or {}
        for record in manifest.get("applied_effects") or []:
            if record.get("effect_key") == action["effect_key"]:
                return {"status": "done", "revision": record["revision"], "effect": record["effect"]}
        return None

    service = DemandApplicationService(
        str(tmp_path), {"change_words": lambda payload: calls.append(payload)},
        effect_resolver=resolver,
    )
    result = service._run_pending("d1")
    assert result["actions"][0]["status"] == "done"
    assert result["actions"][0]["result"]["reconciled_from_external_effect"] is True
    assert calls == []


def test_accepted_chapter_reconciles_after_lost_action_mark(tmp_path: Path) -> None:
    store = DemandActionStore(tmp_path)
    store.ensure_demand(
        demand_id="d1", request_hash="h",
        actions=[{"action_id": "gen-1", "type": "generate", "payload": {"chapter_num": 7}}],
    )
    calls = []
    chapter = {
        "quality_status": "passed", "source_status": "accepted_ai",
        "accepted_hash": "hash-accepted", "run_id": "run-7",
    }
    service = DemandApplicationService(
        str(tmp_path), {"generate": lambda payload: calls.append(payload)},
        chapter_resolver=lambda payload: chapter if payload["chapter_num"] == 7 else None,
    )
    result = service._run_pending("d1")
    assert result["actions"][0]["status"] == "done"
    assert result["actions"][0]["result"]["reconciled_from_external_effect"] is True
    assert calls == []


def test_handler_failure_response_is_not_marked_done(tmp_path: Path) -> None:
    service = DemandApplicationService(
        str(tmp_path),
        {"generate_plot": lambda payload: {"success": True, "response": {
            "action": "chat", "explanation": "❌ 章节生成器未就绪，无法执行自由写作。",
        }}},
    )
    result = service.execute(
        demand_id="d1", raw_prompt="写一章",
        actions=[{"action_id": "a1", "type": "generate_plot"}],
    )
    assert result["actions"][0]["status"] == "failed"


def test_controller_combined_route_executes_all_actions_and_returns_summary(tmp_path: Path) -> None:
    from types import SimpleNamespace

    from core.ai_controller import _run_combined_demand_if_needed
    from core.user_demand_parser import DemandAction

    calls = []
    parsed = SimpleNamespace(
        demand_id="d-route",
        actions=[
            DemandAction(action_id="a1", action_type="custom_plot"),
            DemandAction(action_id="a2", action_type="set_word_count_target", action_params={"target": 300000}),
        ],
    )

    class Planner:
        def get_plan(self, task_id):
            return {"project_dir": str(tmp_path)}

    controller = SimpleNamespace(
        current_task_id="t1", task_planner=Planner(), current_project_dir_path=str(tmp_path),
        _handle_freeform_writing=lambda prompt, demand: calls.append("writing") or {"explanation": "写了"},
        _word_count_target_consume=lambda demand: calls.append("words"),
        _log=lambda *args, **kwargs: None,
    )

    handled, response = _run_combined_demand_if_needed(controller, "写战斗并改30w", parsed, "custom_plot")

    assert handled is True
    assert calls == ["writing", "words"]
    assert response["action"] == "combined_demand"
    assert response["demand_status"] == "done"
    assert len(response["actions"]) == 2


def test_uncertain_generation_effect_requires_adjudication(tmp_path: Path) -> None:
    store = DemandActionStore(tmp_path)
    store.ensure_demand(
        demand_id="d1", request_hash="h",
        actions=[{"action_id": "gen-1", "type": "generate"}],
    )
    service = DemandApplicationService(str(tmp_path), {})
    result = service.reconcile_generation("d1", "gen-1", None)
    assert result["status"] == "uncertain"
    assert "人工裁决" in result["error"]
