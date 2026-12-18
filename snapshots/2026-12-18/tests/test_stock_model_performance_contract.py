"""模型性能记录与最佳版本选择不得被 NaN/非法计数污染。"""
from __future__ import annotations

import math
import threading
from collections import defaultdict
from types import SimpleNamespace

import pytest

from core.stock_model_version_manager import PerformanceRecord, StockModelVersionManager


def _manager(tmp_path):
    manager = StockModelVersionManager.__new__(StockModelVersionManager)
    manager._lock = threading.RLock()
    manager.base_dir = tmp_path
    manager._versions = {"v1": SimpleNamespace(historical_accuracy=[])}
    manager._performance_history = defaultdict(list)
    manager._current_production_version = "v1"
    manager._auto_rollback_enabled = False
    manager._save_performance = lambda: None
    manager._save_versions = lambda: None
    return manager


@pytest.mark.parametrize("accuracy", [math.nan, math.inf, -math.inf, -0.1, 1.1])
def test_record_performance_rejects_non_finite_or_out_of_range_accuracy(tmp_path, accuracy):
    manager = _manager(tmp_path)

    with pytest.raises(ValueError, match="accuracy"):
        manager.record_performance("v1", accuracy, total_predictions=10, correct_predictions=5)

    assert manager._performance_history["v1"] == []


@pytest.mark.parametrize(("total", "correct"), [(10, 11), (-1, 0), (10, -1), (1.5, 1)])
def test_record_performance_rejects_invalid_prediction_counts(tmp_path, total, correct):
    manager = _manager(tmp_path)

    with pytest.raises(ValueError):
        manager.record_performance("v1", 0.5, total, correct)

    assert manager._performance_history["v1"] == []


def test_best_version_ignores_nan_and_unknown_metric(tmp_path):
    manager = _manager(tmp_path)
    manager._versions = {"bad": SimpleNamespace(), "good": SimpleNamespace()}
    manager._performance_history["bad"] = [PerformanceRecord("bad", accuracy=math.nan)]
    manager._performance_history["good"] = [PerformanceRecord("good", accuracy=0.6)]

    assert manager.get_best_version("accuracy") == "good"
    assert manager.get_best_version("does_not_exist") is None


def test_best_version_returns_none_for_all_invalid_values(tmp_path):
    manager = _manager(tmp_path)
    manager._performance_history["v1"] = [PerformanceRecord("v1", accuracy=math.inf)]

    assert manager.get_best_version("accuracy") is None
