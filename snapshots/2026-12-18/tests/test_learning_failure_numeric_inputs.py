"""失败策略衰减和效率趋势不得被坏成功率/质量分/速度中断。"""
from __future__ import annotations

from core.self_learning_failure_mixin import SelfLearningFailureMixin


class _Failure(SelfLearningFailureMixin):
    def __init__(self):
        self.strategies = [{"name": "writing", "description": "", "success_rate": "bad"}]
        self.learning_logs = []
        self.saved = 0

    def _log(self, *_args, **_kwargs):
        pass

    def _save_strategies(self):
        self.saved += 1


def test_failure_rate_bad_value_falls_back_and_decays():
    manager = _Failure()

    assert manager._adjust_strategy_after_failure("reason", "writing") is True
    assert manager.strategies[0]["success_rate"] == 0.45
    assert manager.saved == 1


def _efficiency_logs(scores, speeds):
    return [
        {"type": "generation_efficiency", "quality_score": score, "chars_per_second": speed}
        for score, speed in zip(scores, speeds, strict=True)
    ]


def test_efficiency_trend_skips_non_numeric_scores_and_speeds():
    manager = _Failure()
    manager.learning_logs = _efficiency_logs(
        [80, "bad", None, 75, 40, 42], [20, "bad", None, 18, 5, 6],
    )

    gaps = manager._analyze_efficiency_trends()

    assert any(gap["topic"] == "生成质量持续下降" for gap in gaps)
    assert any(gap["topic"] == "生成速度显著下降" for gap in gaps)


def test_efficiency_trend_ignores_non_mapping_logs():
    manager = _Failure()
    manager.learning_logs = ["bad", None, {"type": "generation_efficiency", "quality_score": 80}]

    assert manager._analyze_efficiency_trends() == []
