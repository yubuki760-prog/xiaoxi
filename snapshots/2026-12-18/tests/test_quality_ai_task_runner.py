"""AI 质检总超时不能被线程池退出时的等待抵消。"""
from __future__ import annotations

import threading
import time

from core.quality_ai_task_runner import run_task_group


def test_timeout_returns_unevaluated_without_waiting_for_running_future():
    release = threading.Event()
    started = threading.Event()

    def slow_check():
        started.set()
        release.wait(5)
        return {"score": 90, "passed": True}

    try:
        begin = time.monotonic()
        result = run_task_group(
            {"world": (slow_check,)}, workers=1, total_timeout=0.05,
        )
        elapsed = time.monotonic() - begin
        assert started.wait(1)
        assert elapsed < 0.5
        assert result["world"]["not_evaluated"] is True
        assert result["world"]["score"] is None
    finally:
        release.set()


def test_successful_task_result_is_preserved():
    result = run_task_group(
        {"world": (lambda: {"score": 88, "passed": True},)},
        workers=1, total_timeout=2,
    )
    assert result["world"]["score"] == 88
