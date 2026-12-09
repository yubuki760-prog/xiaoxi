"""Task 4：组合动作顺序、消息幂等、失败重试与 accepted 效果重建。"""

from pathlib import Path

import pytest

from core.demand_action_store import DemandActionStore, IngressConflictError
from core.demand_application_service import DemandApplicationService


def _actions():
    return [
        {"action_id": "a1", "type": "writing", "payload": {"text": "战斗"}},
        {"action_id": "a2", "type": "change_words", "payload": {"target": 300000}, "depends_on": ["a1"]},
    ]


def test_combined_actions_execute_in_order_and_replay_by_ingress(tmp_path: Path) -> None:
    calls = []

    def writing(payload):
        calls.append(("writing", payload["text"]))
        return {"success": True, "result": "written"}

    def words(payload):
        calls.append(("words", payload["target"]))
        return {"success": True, "revision": 2}

    service = DemandApplicationService(str(tmp_path), {"writing": writing, "change_words": words})
    first = service.execute(
        demand_id="d1", raw_prompt="写战斗+改30w", actions=_actions(),
        ingress_message_id="msg-1",
    )
    second = service.execute(
        demand_id="new-demand-after-reparse", raw_prompt="写战斗+改30w", actions=_actions(),
        ingress_message_id="msg-1",
    )

    assert [item[0] for item in calls] == ["writing", "words"]
    assert first["status"] == "done"
    assert second["idempotent_replay"] is True
    assert second["demand_id"] == "d1"
    assert len(calls) == 2


def test_same_ingress_different_hash_rejected_and_different_ingress_not_deduped(tmp_path: Path) -> None:
    calls = []
    service = DemandApplicationService(
        str(tmp_path), {"writing": lambda payload: calls.append(payload) or {"success": True}},
    )
    service.execute(
        demand_id="d1", raw_prompt="原文A", actions=[{"action_id": "a1", "type": "writing"}],
        ingress_message_id="msg-1",
    )
    with pytest.raises(IngressConflictError):
        service.execute(
            demand_id="d2", raw_prompt="原文B", actions=[{"action_id": "a2", "type": "writing"}],
            ingress_message_id="msg-1",
        )

    other = service.execute(
        demand_id="d3", raw_prompt="原文A", actions=[{"action_id": "a3", "type": "writing"}],
        ingress_message_id="msg-2",
    )
    assert other["demand_id"] == "d3"
    assert len(calls) == 2


def test_failed_dependency_blocks_later_action_and_retry_uses_new_attempt(tmp_path: Path) -> None:
    attempts = {"writing": 0, "words": 0}

    def writing(payload):
        attempts["writing"] += 1
        if attempts["writing"] == 1:
            return {"success": False, "error": "temporary"}
        return {"success": True}

    def words(payload):
        attempts["words"] += 1
        return {"success": True}

    service = DemandApplicationService(str(tmp_path), {"writing": writing, "change_words": words})
    first = service.execute(demand_id="d1", raw_prompt="组合", actions=_actions())

    assert first["actions"][0]["status"] == "failed"
    assert first["actions"][1]["status"] == "skipped"
    assert attempts == {"writing": 1, "words": 0}

    retried = service.retry_action("d1", "a1")
    assert retried["actions"][0]["attempt"] == 2
    assert retried["actions"][0]["attempt_id"]
    # 重试成功后，后续依赖动作可由显式继续执行推进。
    continued = service._run_pending("d1")
    assert continued["actions"][1]["status"] == "done"
    assert attempts["words"] == 1


def test_unsupported_action_is_visible_and_blocks_dependents(tmp_path: Path) -> None:
    service = DemandApplicationService(str(tmp_path), {})
    result = service.execute(
        demand_id="d1", raw_prompt="做未知操作",
        actions=[
            {"action_id": "a1", "type": "unknown"},
            {"action_id": "a2", "type": "writing", "depends_on": ["a1"]},
        ],
    )
    assert result["actions"][0]["status"] == "unsupported"
    assert result["actions"][1]["status"] == "skipped"


def test_single_word_count_failure_is_not_reported_as_updated():
    from core.ai_controller_demand_helpers import _dispatch_single_demand

    class Controller:
        def _log(self, *_args, **_kwargs):
            return None

        def _word_count_target_consume(self, _demand):
            return False

    handled, response = _dispatch_single_demand(
        Controller(), "改30万字", {"demand_id": "d-fail"}, "word_count_target",
    )

    assert handled is True
    assert response["success"] is False
    assert response["action"] == "word_count_target"
    assert response["status"] == "failed"
    assert "未更新" in response["explanation"]


def test_single_word_count_cas_conflict_returns_current_revision_and_reload_hint():
    from core.ai_controller_demand_helpers import _dispatch_single_demand
    from core.plan_manifest import RevisionConflictError

    class Controller:
        def _log(self, *_args, **_kwargs):
            return None

        def _word_count_target_consume(self, _demand):
            raise RevisionConflictError(3, 7, "task-1")

    handled, response = _dispatch_single_demand(
        Controller(), "改30万字", {"demand_id": "d-cas"}, "word_count_target",
    )

    assert handled is True
    assert response["status"] == "conflict"
    assert response["success"] is False
    assert response["expected_revision"] == 3
    assert response["current_revision"] == 7
    assert response["reload_required"] is True
    assert "重试" in response["explanation"]


def test_combined_cas_conflict_is_structured_and_retry_uses_new_attempt(tmp_path: Path) -> None:
    from core.plan_manifest import RevisionConflictError

    attempts = {"words": 0, "later": 0}

    def words(_payload):
        attempts["words"] += 1
        if attempts["words"] == 1:
            raise RevisionConflictError(3, 7, "task-1")
        return {"success": True, "revision": 8}

    def later(_payload):
        attempts["later"] += 1
        return {"success": True}

    service = DemandApplicationService(str(tmp_path), {"change_words": words, "writing": later})
    actions = [
        {"action_id": "a1", "type": "change_words"},
        {"action_id": "a2", "type": "writing", "depends_on": ["a1"]},
    ]
    first = service.execute(demand_id="d-cas", raw_prompt="改字数并续写", actions=actions)
    assert first["status"] == "conflict"
    conflict = first["actions"][0]
    assert conflict["status"] == "conflict"
    assert conflict["result"]["reload_required"] is True
    assert conflict["result"]["expected_revision"] == 3
    assert conflict["result"]["current_revision"] == 7
    assert first["actions"][1]["status"] == "skipped"
    assert attempts == {"words": 1, "later": 0}

    retried = service.retry_action("d-cas", "a1")
    assert retried["actions"][0]["status"] == "done"
    assert retried["actions"][0]["attempt"] == 2
    continued = service._run_pending("d-cas")
    assert continued["actions"][1]["status"] == "done"
    assert attempts == {"words": 2, "later": 1}
