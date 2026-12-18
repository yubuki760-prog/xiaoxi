"""版本回测临时替换学习权重后，所有退出路径都必须恢复原模型。"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.stock_model_version_manager import StockModelVersionManager


class FileLearningTracker:
    def __init__(self, path: Path):
        self.path = path

    def load_learning_model(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save_learning_model(self, model):
        self.path.write_text(json.dumps(model), encoding="utf-8")


def _manager(tmp_path: Path) -> StockModelVersionManager:
    manager = StockModelVersionManager.__new__(StockModelVersionManager)
    manager._lock = threading.RLock()
    manager.base_dir = tmp_path
    manager._versions = {"v1": SimpleNamespace(backtest_results={})}
    manager.load_snapshot = lambda version_id: {"momentum": 9.0}
    manager._save_versions = lambda: None
    return manager


def _original_model(tmp_path: Path) -> dict:
    path = tmp_path / "data" / "self_awareness" / "stock_prediction_learning_model.json"
    path.parent.mkdir(parents=True)
    model = {"feature_weights": {"momentum": 1.0}, "overall": {"accuracy": 0.7}}
    path.write_text(json.dumps(model), encoding="utf-8")
    return model


@pytest.mark.parametrize(("raw", "expected"), [
    ("{broken", {}),
    ("[]", "empty"),
    ("null", "empty"),
])
def test_learning_store_preserves_invalid_model_fallback(tmp_path, raw, expected):
    from core.stock_learning_model_store import EMPTY_LEARNING_MODEL, StockLearningModelStore

    store = StockLearningModelStore(tmp_path)
    store.learning_dir.mkdir(parents=True)
    store.learning_path.write_text(raw, encoding="utf-8")
    assert store.load() == (EMPTY_LEARNING_MODEL if expected == "empty" else expected)


@pytest.mark.parametrize("outcome", ["success", "error_result", "raise"])
def test_backtest_restores_original_learning_model(tmp_path, monkeypatch, outcome):
    from core import stock_prediction_learning as learning

    original = _original_model(tmp_path)
    path = tmp_path / "data" / "self_awareness" / "stock_prediction_learning_model.json"
    tracker = FileLearningTracker(path)
    monkeypatch.setattr(learning, "get_stock_prediction_learning_tracker", lambda base: tracker)

    class Engine:
        def run_backtest(self, data):
            assert tracker.load_learning_model()["feature_weights"] == {"momentum": 9.0}
            if outcome == "raise":
                raise RuntimeError("backtest blew up")
            return {"error": "bad data"} if outcome == "error_result" else {"sharpe": 1.2}

    result = _manager(tmp_path).run_backtest_for_version("v1", Engine(), [{"close": 1}])

    if outcome == "raise":
        assert result == {"error": "backtest blew up"}
    elif outcome == "error_result":
        assert result == {"error": "bad data"}
    else:
        assert result == {"sharpe": 1.2}
    assert tracker.load_learning_model() == original
