"""空行情与历史K线不得被质量监控误判为实时优质数据。"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

import pytest

from core.stock_data_quality_monitor import (
    AnomalyType,
    DataConsistencyDetector,
    DataQualityLevel,
    MissingFieldDetector,
    PriceAnomalyDetector,
    StockBarData,
    StockDataQualityMonitor,
    TimeDelayDetector,
)


def _bar(symbol="600000", timestamp=None, close=10.0):
    return StockBarData(
        symbol=symbol,
        timestamp=timestamp or datetime.now(),
        open_price=close,
        high_price=close + 0.2,
        low_price=close - 0.2,
        close_price=close,
        volume=1000,
        source="test",
    )


def _monitor(tmp_path, monkeypatch=None):
    monitor = StockDataQualityMonitor(
        persistence_path=str(tmp_path / "quality.json"),
    )
    monitor._history = []
    monitor._anomalies = []
    monitor._degradation_records = []
    if monkeypatch is not None:
        monkeypatch.setattr(monitor, "_save_to_disk", lambda: None)
        monkeypatch.setattr(monitor, "_evaluate_degradation", lambda snapshot: None)
    return monitor


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf])
def test_non_finite_ohlc_is_not_perfect_quality(bad_value):
    bar = _bar()
    bar.open_price = bar.high_price = bar.low_price = bar.close_price = bad_value

    missing_score, missing, _ = MissingFieldDetector().detect([bar], {})
    price_score, price_anomalies, _ = PriceAnomalyDetector().detect([bar], {})
    consistency_score, consistency, _ = DataConsistencyDetector().detect([bar], {})

    assert missing
    assert missing_score < 100
    assert price_anomalies
    assert price_score < 100
    assert consistency
    assert consistency_score < 100
    assert all(math.isfinite(item.severity) for item in missing + price_anomalies + consistency)


def test_non_finite_volume_is_missing_and_valid_bar_still_clean():
    bar = _bar()
    bar.volume = math.nan
    score, _, details = MissingFieldDetector().detect([bar], {})
    assert score < 100
    assert "缺失 1 条" in details

    valid_score, valid_anomalies, _ = MissingFieldDetector().detect([_bar()], {})
    assert valid_score == 100
    assert valid_anomalies == []


def test_empty_scan_is_critical_not_excellent(tmp_path, monkeypatch):
    snapshot = _monitor(tmp_path, monkeypatch).scan_data([])

    assert snapshot.total_records == 0
    assert snapshot.overall_score == 0.0
    assert snapshot.quality_level == DataQualityLevel.CRITICAL
    assert any(a.anomaly_type == AnomalyType.MISSING_FIELD for a in snapshot.anomalies)


def test_check_empty_dict_remains_invalid(tmp_path, monkeypatch):
    result = _monitor(tmp_path, monkeypatch).check_data_quality({})

    assert result["score"] == 0
    assert result["is_valid"] is False


def test_historical_bars_only_latest_per_symbol_are_checked_for_delay():
    now = datetime.now()
    old = _bar(timestamp=now - timedelta(days=30))
    latest = _bar(timestamp=now)
    detector = TimeDelayDetector()

    score, anomalies, details = detector.detect([old, latest], {})

    assert anomalies == []
    assert score >= 99.9
    assert "1 个最新时间戳" in details


def test_stale_latest_bar_is_still_detected():
    old = _bar(timestamp=datetime.now() - timedelta(days=30))
    detector = TimeDelayDetector()

    score, anomalies, _ = detector.detect([old], {})

    assert len(anomalies) == 1
    assert score < 100.0


def test_scan_state_keeps_configured_history_and_anomaly_limits(tmp_path, monkeypatch):
    import core.stock_data_quality_monitor as monitor_module

    monkeypatch.setattr(monitor_module, "MAX_HISTORY_RECORDS", 1)
    monitor = _monitor(tmp_path, monkeypatch)
    monitor._history = [object()]
    monitor._anomalies = [object(), object()]
    scans_before = monitor._scan_count

    snapshot = monitor.scan_data([])

    assert monitor._history == [snapshot]
    assert len(monitor._anomalies) == 2
    assert monitor._anomalies[-1] is snapshot.anomalies[-1]
    assert monitor._current_score == 0.0
    assert monitor._scan_count == scans_before + 1


def test_critical_degradation_switches_to_available_fallback(tmp_path, monkeypatch):
    from core.stock_data_quality_monitor import DegradationAction, QualitySnapshot

    monitor = _monitor(tmp_path, monkeypatch)
    del monitor._evaluate_degradation
    monitor._active_source = "primary"
    monitor._fallback_sources = {"primary": ["blocked", "backup"]}
    monitor._untrusted_sources = {"blocked"}
    snapshot = QualitySnapshot(
        snapshot_id="s1", scanned_at=datetime.now(), overall_score=10.0,
        quality_level=DataQualityLevel.CRITICAL, dimension_scores=[],
        anomalies=[], data_source_healths=[], total_records=0,
        symbols_scanned=[], scan_duration_ms=0.0,
    )

    monitor._evaluate_degradation(snapshot)

    assert monitor._active_source == "backup"
    record = monitor._degradation_records[-1]
    assert record.action == DegradationAction.SWITCH_SOURCE
    assert record.from_source == "primary"
    assert record.to_source == "backup"


def test_critical_degradation_without_fallback_marks_source_untrusted(tmp_path, monkeypatch):
    from core.stock_data_quality_monitor import DegradationAction, QualitySnapshot

    monitor = _monitor(tmp_path, monkeypatch)
    del monitor._evaluate_degradation
    monitor._active_source = "primary"
    monitor._fallback_sources = {"primary": ["blocked"]}
    monitor._untrusted_sources = {"blocked"}
    snapshot = QualitySnapshot(
        snapshot_id="s2", scanned_at=datetime.now(), overall_score=10.0,
        quality_level=DataQualityLevel.CRITICAL, dimension_scores=[],
        anomalies=[], data_source_healths=[], total_records=0,
        symbols_scanned=[], scan_duration_ms=0.0,
    )

    monitor._evaluate_degradation(snapshot)

    assert "primary" in monitor._untrusted_sources
    assert monitor._degradation_records[-1].action == DegradationAction.MARK_UNTRUSTED
