"""能力降级告警的真实阈值与文案契约。"""

from core.capability_degradation import CapabilityDegradationTracker, DegradationLevel


def test_frequent_alert_reports_window_and_event_count():
    original = CapabilityDegradationTracker._instance
    try:
        CapabilityDegradationTracker._instance = None
        tracker = CapabilityDegradationTracker()
        for _ in range(5):
            tracker.register_degradation(
                "capability_alert_contract",
                DegradationLevel.GRACEFUL,
                reason="test",
            )

        alerts = [a for a in tracker.get_alerts(20) if a["capability"] == "capability_alert_contract"]
        assert len(alerts) == 1
        assert alerts[0]["alert_type"] == "frequent_degradation"
        assert "10 分钟内 5 次降级" in alerts[0]["message"]
        assert "阈值 5 次" in alerts[0]["message"]
    finally:
        CapabilityDegradationTracker._instance = original
