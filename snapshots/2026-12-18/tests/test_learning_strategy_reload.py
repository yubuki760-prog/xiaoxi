"""学习策略重载失败必须显式失败，坏成功率/计数不得污染EMA。"""
from __future__ import annotations

import json
from pathlib import Path

from core.self_learning_strategy_mixin import SelfLearningStrategyMixin


class _Strategies(SelfLearningStrategyMixin):
    def __init__(self, path):
        self.strategy_file = str(path)
        self.strategies = [{"id": "s1", "name": "策略", "success_rate": 0.8, "usage_count": 2}]
        self.logs = []

    def _log(self, message, level="INFO"):
        self.logs.append((message, level))

    def _save_strategies(self):
        return None


def test_missing_or_corrupt_reload_reports_failure(tmp_path):
    missing = _Strategies(tmp_path / "missing.json")
    result = missing.reload_strategies()
    assert result["success"] is False
    assert result["strategies_reloaded"] == 0

    corrupt_path = tmp_path / "bad.json"
    corrupt_path.write_text("{bad", encoding="utf-8")
    corrupt = _Strategies(corrupt_path)
    result = corrupt.reload_strategies()
    assert result["success"] is False
    assert corrupt.strategies[0]["id"] == "s1"


def test_non_list_and_non_dict_rows_are_rejected(tmp_path):
    path = tmp_path / "strategies.json"
    path.write_text(json.dumps({"strategies": {}}), encoding="utf-8")
    manager = _Strategies(path)
    assert manager.reload_strategies()["success"] is False

    path.write_text(json.dumps({"strategies": ["bad", {"id": "s2"}]}), encoding="utf-8")
    result = manager.reload_strategies()
    assert result["success"] is False
    assert manager.strategies[0]["id"] == "s1"


def test_bad_old_rate_and_count_fall_back_to_safe_values():
    manager = _Strategies(Path("unused"))
    manager.strategies = [{"id": "s1", "name": "策略", "success_rate": "bad", "usage_count": None}]

    manager._update_strategy_success_rate("s1", True)

    assert manager.strategies[0]["success_rate"] == 0.65
    assert manager.strategies[0]["usage_count"] == 1
