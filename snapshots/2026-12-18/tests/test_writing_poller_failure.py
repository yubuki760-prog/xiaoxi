"""写作中心轮询在渲染异常后必须显示错误并继续下一周期。"""
from __future__ import annotations

from types import SimpleNamespace

from core.gui_writing_center_polling import WritingCenterPoller


def test_poller_render_failure_reports_and_schedules_next_cycle():
    schedules: list[str] = []

    def fail_render(_snapshot):
        message = "bad snapshot row"
        raise ValueError(message)

    def schedule_after(_delay, _callback):
        schedules.append("scheduled")
        return "after-1"

    center = SimpleNamespace(
        destroyed=False,
        detail_var=SimpleNamespace(set=schedules.append),
        render=fail_render,
        after=schedule_after,
    )
    poller = WritingCenterPoller(center, refresh_ms=1500)
    poller.in_flight = True

    poller.apply_result({"state": "empty"}, generation=0, error="")

    assert schedules[0].startswith("状态渲染失败，将在下个周期重试")
    assert "bad snapshot row" in schedules[0]
    assert schedules[-1] == "scheduled"
    assert poller.in_flight is False
