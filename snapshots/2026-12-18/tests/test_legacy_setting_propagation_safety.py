"""Setting propagation must distinguish verified no-conflict from detection failure.

Also covers setting-mutation atomicity: auxiliary asset failures after a committed
ledger downgrade to warnings, malformed ledgers are rejected structurally, legacy
cards without IDs get a derived identity, and renames follow into the graph.
"""
import json
from pathlib import Path

from core.ai_controller_demand_support import _setting_change_feedback
from core.character_relationship_graph import CharacterRelationshipGraph
from core.setting_change_propagator import SettingChangePropagator
from core.setting_mutation_service import apply_setting_mutation


class _BrokenConflictEngine:
    def detect_conflicts(self, content):
        raise RuntimeError("engine unavailable")


class _ConflictEngine:
    def __init__(self, result):
        self.result = result

    def detect_conflicts(self, content):
        return self.result


def _change():
    return {"setting_id": "genre", "content": {"new_genre": "悬疑"}}


def test_detection_exception_is_explicit_unverified():
    propagator = SettingChangePropagator()
    propagator._conflict_engine = _BrokenConflictEngine()

    result = propagator.propagate_change(_change())

    assert result["propagated"] is True
    assert result["detection_ok"] is False
    assert result["conflicts"] == []
    assert "未完成" in result["detection_error"]


def test_feedback_does_not_claim_safe_when_detection_failed():
    feedback = _setting_change_feedback(
        "MODIFY", "genre", "题材调整", [],
        {"propagated": True, "detection_ok": False, "conflicts": [], "detection_error": "未完成"},
    )

    assert "冲突检测未完成" in feedback
    assert "✅ 无冲突" not in feedback
    assert "已安全传播" not in feedback


def test_normal_no_conflict_and_conflict_feedback_are_unchanged():
    propagator = SettingChangePropagator()
    propagator._conflict_engine = _ConflictEngine({"conflicts": []})
    clean = propagator.propagate_change(_change())
    assert clean["detection_ok"] is True
    assert "无冲突" in _setting_change_feedback("MODIFY", "genre", "调整", [], clean)

    propagator._conflict_engine = _ConflictEngine({
        "conflicts": [{"severity": "critical", "setting_id": "world"}]
    })
    conflict = propagator.propagate_change(_change())
    assert len(conflict["conflicts"]) == 1
    assert "检测到 1 个冲突" in _setting_change_feedback("MODIFY", "genre", "调整", [], conflict)


def _project(tmp_path: Path, cards: list) -> Path:
    (tmp_path / "system").mkdir()
    (tmp_path / "03_设定").mkdir()
    (tmp_path / "system" / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": cards, "long_form_policy": {}}, ensure_ascii=False),
        encoding="utf-8",
    )
    return tmp_path


def _ledger(project: Path) -> dict:
    return json.loads((project / "system" / "setting_ledger.json").read_text(encoding="utf-8"))


def test_refresh_failure_after_commit_reports_warnings(monkeypatch, tmp_path):
    project = _project(tmp_path, [{"id": "c1", "name": "林旧", "card_type": "character"}])
    import core.setting_identity_assets as assets

    def boom(*_args, **_kwargs):
        raise RuntimeError("simulated index write failure")

    monkeypatch.setattr(assets, "refresh_card_assets", boom)
    result = apply_setting_mutation(
        project, operation="MODIFY", setting_id="c1",
        target_card={"id": "c1", "name": "林旧"}, target_setting="林旧",
        description="把林旧的名字改成林澈",
    )
    assert result["success"] is True
    assert result["status"] == "applied_with_warnings"
    assert "刷新失败" in result["warnings"][0]
    assert _ledger(project)["setting_cards"][0]["name"] == "林澈"
    retry = apply_setting_mutation(
        project, operation="MODIFY", setting_id="林旧",
        target_card={"name": "林旧"}, target_setting="林旧",
        description="把林旧的名字改成林澈",
    )
    assert retry["status"] == "already_applied"


def test_malformed_cards_rejected_with_structured_ledger_error(tmp_path):
    project = _project(
        tmp_path, [None, "bad", {"id": "c1", "name": "林旧", "card_type": "character"}],
    )
    result = apply_setting_mutation(
        project, operation="DELETE", setting_id="c1",
        target_card={"id": "c1", "name": "林旧"}, target_setting="林旧",
        description="删除林旧",
    )
    assert result["success"] is False
    assert result["status"] == "invalid_ledger"
    assert result["invalid_index"] == 0
    assert len(_ledger(project)["setting_cards"]) == 3


def test_missing_card_id_is_derived_not_backfilled_from_caller(tmp_path):
    project = _project(tmp_path, [{"name": "林旧", "card_type": "character"}])
    result = apply_setting_mutation(
        project, operation="DELETE", setting_id="c1",
        target_card={"id": "c1", "name": "林旧"}, target_setting="林旧",
        description="删除林旧",
    )
    assert result["status"] == "applied"
    assert result["card_id"].startswith("character_")
    assert _ledger(project)["setting_cards"] == []


def test_rename_synchronizes_relationship_graph(tmp_path):
    project = _project(tmp_path, [
        {"id": "c1", "name": "林旧", "card_type": "character"},
        {"id": "c2", "name": "苏晚", "card_type": "character"},
    ])
    graph = CharacterRelationshipGraph.activate_project(str(project))
    graph.add_character("c1", "林旧", role_type="protagonist")
    graph.add_character("c2", "苏晚")
    graph.add_relationship("c1", "c2", "FRIEND")
    result = apply_setting_mutation(
        project, operation="MODIFY", setting_id="c1",
        target_card={"id": "c1", "name": "林旧"}, target_setting="林旧",
        description="把林旧的名字改成林澈",
    )
    assert result["relationship_graph_updates"] == 1
    assert graph.get_character("c1").name == "林澈"
    graph_file = project / "system" / "character_relationships" / "relationship_graph.json"
    assert "林澈" in graph_file.read_text(encoding="utf-8")
