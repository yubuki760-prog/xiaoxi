"""学习资源与策略选择面对坏历史数据时不得中断，也不得把坏成功率当0。"""
from __future__ import annotations

from core.self_learning_discovery_mixin import SelfLearningDiscoveryMixin as Mixin


class _Discovery(Mixin):
    def __init__(self):
        self.is_online = False
        self.cross_project_learning_enabled = False
        self.knowledge_manager = None
        self.strategies = [
            {"id": "s1", "name": "一", "success_rate": "bad", "usage_count": None},
            {"id": "s2", "name": "二", "success_rate": 0.8, "usage_count": 2},
        ]
        self.saved = 0

    def _log(self, *_args, **_kwargs):
        pass

    def _save_strategies(self):
        self.saved += 1

    def _extract_keywords(self, _text):
        return []


def test_find_resources_skips_non_dict_and_limits_safely(monkeypatch):
    discovery = _Discovery()
    monkeypatch.setattr(
        discovery, "_find_existing_resources",
        lambda _keywords: [None, {"type": "knowledge_base", "title": "有效"}],
    )
    resources = discovery.find_learning_resources({"user_request": "x"}, max_resources="bad")
    assert len(resources) == 1
    assert resources[0]["title"] == "有效"
    assert 0 <= resources[0]["quality_score"] <= 1

    assert discovery.find_learning_resources({"user_request": "x"}, max_resources=0) == []


def test_select_method_bad_success_rate_does_not_crash(monkeypatch):
    discovery = _Discovery()
    monkeypatch.setattr("core.self_learning_discovery_mixin.random.random", lambda: 1.0)
    selected = discovery.select_learning_method({"gap_type": "unknown"}, [None, {}])
    assert selected["id"] in {"s1", "s2"}
    assert discovery.saved == 1


def test_select_method_prefers_valid_high_success(monkeypatch):
    discovery = _Discovery()
    monkeypatch.setattr("core.self_learning_discovery_mixin.random.random", lambda: 1.0)
    selected = discovery.select_learning_method({"gap_type": "code_knowledge"}, [])
    assert selected["id"] == "s2"
