"""IPC 请求时间窗必须拒绝未来/非有限时间戳及非法有效期。"""
from __future__ import annotations

import json
import time

import pytest

from core.writing_entry_ipc import read_valid_request


def _request(tmp_path, requested_at):
    path = tmp_path / "request.json"
    path.write_text(json.dumps({
        "action": "open_writing_center", "requested_at": requested_at,
    }), encoding="utf-8")
    return path


@pytest.mark.parametrize("requested_at", [float("nan"), float("inf"), -1, time.time() + 3600])
def test_invalid_or_future_request_time_is_rejected(tmp_path, requested_at):
    assert read_valid_request(_request(tmp_path, requested_at), 120) is None


def test_negative_or_non_finite_max_age_rejects_request(tmp_path):
    path = _request(tmp_path, time.time())
    assert read_valid_request(path, -1) is None
    assert read_valid_request(path, float("nan")) is None
    assert read_valid_request(path, float("inf")) is None
