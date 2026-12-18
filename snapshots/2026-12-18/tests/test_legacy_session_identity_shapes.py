"""Malformed persisted PID must classify as unknown instead of breaking status."""

from __future__ import annotations

from tools.session_process_identity import classify


def test_non_numeric_pid_is_identity_unknown() -> None:
    result = classify({
        "status": "active",
        "process_identity": {
            "pid": "not-a-pid",
            "pid_scope": "persistent_host",
            "process_started_at": "2026-01-01T00:00:00+00:00",
        },
    })

    assert result["state"] == "identity_unknown"
    assert result["recoverable"] is False


def test_non_mapping_identity_falls_back_to_legacy_unknown() -> None:
    result = classify({"status": "active", "process_identity": ["bad"]})

    assert result["state"] == "identity_unknown"
