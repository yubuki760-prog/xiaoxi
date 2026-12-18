# -*- coding: utf-8 -*-
"""问题 #13 红相测试：stock_prediction_confidence_engine 臆造符号。

1) update_weights 调用未定义的 _save_confidence_history（主路径必崩）
2) _save_calibration_data 持久化失败 except 分支调用未定义的 _log
"""
import pytest

pytestmark = pytest.mark.allow_quiet_fallback(reason="问题#13 红相：core/__init__ 启动防护延迟线程副作用拦截")

from core.stock_prediction_confidence_engine import StockPredictionConfidenceEngine
from core.stock_prediction_confidence_engine import ConfidenceFactorWeights


@pytest.fixture
def engine(tmp_path):
    eng = StockPredictionConfidenceEngine(base_dir=str(tmp_path))
    # 重置单例内部校准缓存，避免测试间污染
    eng._calibration_cache = {
        "calibration_history": [],
        "coefficients": {},
        "last_updated": "2026-10-08T00:00:00",
    }
    return eng


def test_update_weights_calls_save_confidence_history(engine, monkeypatch):
    """修复前：update_weights 直接抛 AttributeError('_save_confidence_history')。"""
    saved = []
    monkeypatch.setattr(engine, "_save_calibration_data", lambda: saved.append(1))
    w = ConfidenceFactorWeights()
    # 修复前此调用抛 AttributeError；修复后返回 None 且触发持久化
    engine.update_weights(w)
    assert saved, "update_weights 应触发校准历史持久化"


def test_save_calibration_failure_logs_without_crash(engine, monkeypatch):
    """修复前：_save_calibration_data 的 except 分支调用未定义 _log 抛 AttributeError。"""
    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr("core.stock_prediction_confidence_engine.json.dumps", boom)
    # 修复前：OSError 被 except 捕获后转抛 AttributeError('_log')；修复后静默返回 None
    result = engine._save_calibration_data()
    # 真实断言：契约「持久化失败绝不向上抛，静默返回 None」
    # 修复前此调用必抛 AttributeError → 断言无法到达即失败；修复后返回 None 才通过
    assert result is None, "_save_calibration_data 持久化失败时必须静默返回 None，不得上抛"
