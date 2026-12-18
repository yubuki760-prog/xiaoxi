"""进化协调广播必须可验证，失败时不得宣称所有层级已收到。"""

from __future__ import annotations

from core.evolution_coordinator import EvolutionCoordinator
from core.intelligent_orchestrator import IntelligentOrchestrator
from core.ultimate_writing_enhancer import UltimateWritingEnhancer


class _Publisher:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def __call__(self, event_name, **payload):
        self.calls.append((event_name, payload))
        if self.error:
            raise self.error
        return {"success": True}


def _coordinator(tmp_path, publisher):
    return EvolutionCoordinator(tmp_path, publisher=publisher)


def test_execution_broadcast_publishes_and_records_delivery(tmp_path):
    publisher = _Publisher()
    coordinator = _coordinator(tmp_path, publisher)

    status = coordinator.broadcast_execution_result({"success": True, "applied_count": 2})

    assert status["recorded"] is True
    assert status["published"] is True
    assert publisher.calls[0][0] == "evolution.execution_result"
    assert publisher.calls[0][1]["data"]["result"]["applied_count"] == 2
    assert "已发布" in coordinator._coordination_history[-1].resolution


def test_broadcast_failure_is_visible_and_not_falsely_claimed(tmp_path):
    publisher = _Publisher(RuntimeError("bus down"))
    coordinator = _coordinator(tmp_path, publisher)

    status = coordinator.broadcast_strategy_update({"type": "adjust"})

    assert status["recorded"] is True
    assert status["published"] is False
    assert "bus down" in status["error"]
    assert "已广播" not in coordinator._coordination_history[-1].resolution
    assert "发布失败" in coordinator._coordination_history[-1].resolution


def test_bus_failure_report_is_not_marked_published(tmp_path):
    publisher = _Publisher()
    publisher.error = None

    def failed_report(_event_name, **_payload):
        return {"success": False, "failed": 1, "error": "handler failed"}

    coordinator = _coordinator(tmp_path, failed_report)

    status = coordinator.broadcast_execution_result({"success": True})

    assert status["published"] is False
    assert "handler failed" in status["error"]
    assert "发布失败" in coordinator._coordination_history[-1].resolution


def test_unconfigured_publisher_is_not_called_and_not_claimed(tmp_path):
    coordinator = EvolutionCoordinator(tmp_path, publisher=False)

    status = coordinator.broadcast_meta_decision({"type": "merge"})

    assert status["published"] is False
    assert status["reason"] == "publisher_disabled"
    assert "未配置事件分发" in coordinator._coordination_history[-1].resolution


def test_stub_orchestrator_does_not_claim_knowledge_saved(tmp_path):
    orchestrator = IntelligentOrchestrator(knowledge_file=str(tmp_path / "knowledge.json"))

    result = orchestrator.save_knowledge(str(tmp_path / "knowledge.json"))

    assert result["success"] is False
    assert result["saved"] is False
    assert result["mode"] == "stub"


def test_stub_orchestrator_does_not_claim_meta_learning_executed(tmp_path):
    orchestrator = IntelligentOrchestrator(knowledge_file=str(tmp_path / "knowledge.json"))

    result = orchestrator.run_meta_learning()

    assert result["success"] is False
    assert result["mode"] == "stub"
    assert result["reason"] == "stub_not_executed"
    assert result["improvements"] == []


def test_ultimate_enhancer_forwards_existing_orchestrator_methods(tmp_path):
    orchestrator = IntelligentOrchestrator(knowledge_file=str(tmp_path / "knowledge.json"))
    enhancer = UltimateWritingEnhancer.__new__(UltimateWritingEnhancer)
    enhancer._orchestrator = orchestrator

    learning = enhancer.run_meta_learning()
    saved = enhancer.save_knowledge(str(tmp_path / "knowledge.json"))

    assert learning["mode"] == "stub"
    assert learning["success"] is False
    assert learning["reason"] == "stub_not_executed"
    assert saved["success"] is False
    assert saved["saved"] is False
