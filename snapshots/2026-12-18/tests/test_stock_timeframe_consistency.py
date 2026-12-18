"""多周期评分不得把数据缺失或方向分歧包装成高一致性。"""
from __future__ import annotations

from core.stock_multi_timeframe_analyzer import (
    SingleTimeFrameAnalysis,
    StockMultiTimeframeAnalyzer,
    TimeFrame,
    TrendDirection,
)


def _analysis(tf: TimeFrame, direction: TrendDirection, confidence: float, score: float = 70):
    return SingleTimeFrameAnalysis(
        timeframe=tf,
        available=True,
        kline_count=100,
        trend_direction=direction,
        direction_confidence=confidence,
        technical_score=score,
    )


def test_two_available_timeframes_are_not_three_way_resonance():
    analyzer = StockMultiTimeframeAnalyzer()
    daily = _analysis(TimeFrame.DAILY, TrendDirection.BULLISH, 0.9)
    weekly = _analysis(TimeFrame.WEEKLY, TrendDirection.BULLISH, 0.8)
    monthly = _analysis(TimeFrame.MONTHLY, TrendDirection.UNKNOWN, 0.0)

    resonance, score, description = analyzer._check_all_resonance(daily, weekly, monthly)

    assert resonance is False
    assert score == 0.0
    assert "至少需要三个" in description


def test_resonance_average_uses_only_available_directions():
    analyzer = StockMultiTimeframeAnalyzer()
    daily = _analysis(TimeFrame.DAILY, TrendDirection.BULLISH, 0.9)
    weekly = _analysis(TimeFrame.WEEKLY, TrendDirection.BULLISH, 0.8)
    monthly = _analysis(TimeFrame.MONTHLY, TrendDirection.BULLISH, 0.7)

    resonance, score, _ = analyzer._check_all_resonance(daily, weekly, monthly)

    assert resonance is True
    assert score == 92.0


def test_opposite_directions_have_low_overall_consistency():
    analyzer = StockMultiTimeframeAnalyzer()
    daily = _analysis(TimeFrame.DAILY, TrendDirection.BULLISH, 0.95)
    weekly = _analysis(TimeFrame.WEEKLY, TrendDirection.BEARISH, 0.95)
    monthly = _analysis(TimeFrame.MONTHLY, TrendDirection.BULLISH, 0.95)

    consistency = analyzer._analyze_consistency(daily, weekly, monthly)

    assert consistency.divergence_detected is True
    assert consistency.overall_consistency_score < 50.0


def test_single_available_timeframe_does_not_claim_cross_timeframe_agreement():
    analyzer = StockMultiTimeframeAnalyzer()
    daily = _analysis(TimeFrame.DAILY, TrendDirection.BULLISH, 0.9)

    consistency = analyzer._analyze_consistency(daily, None, None)

    assert consistency.overall_consistency_score == 0.0
    assert consistency.overall_description == ""
