from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tools import gate_issue_marker as marker
from tools import gate_issue_marker_followup as followup


def _report(root: Path, **overrides):
    args: dict[str, Any] = {
        "category": "gate_failure",
        "title": "ruff EM101 core/example.py",
        "dedupe_key": "ruff|core/example.py|EM101",
        "session": "session-a",
        "source": "gate",
        "files": ["core/example.py"],
        "evidence": "baseline 0 -> 1",
        "run_id": "run-1",
    }
    args.update(overrides)
    return marker.report_issue(root, **args)


def test_override_transfers_stale_claim_with_user_approval(tmp_path):
    issue_id = _report(tmp_path)["issue"]["issue_id"]
    marker.claim_issue(tmp_path, issue_id, session="session-a")

    with pytest.raises(marker.MarkerError, match="approved-by"):
        followup.override_issue(
            tmp_path, issue_id, old_session="session-a", new_session="session-b",
            reason="旧会话已 done", approved_by="",
        )
    with pytest.raises(marker.MarkerError, match="session-a"):
        followup.override_issue(
            tmp_path, issue_id, old_session="wrong-session", new_session="session-b",
            reason="旧会话已 done", approved_by="user",
        )

    taken = followup.override_issue(
        tmp_path, issue_id, old_session="session-a", new_session="session-b",
        reason="旧会话已 done，用户最高交接授权接管", approved_by="user",
    )
    assert taken["status"] == "in_progress"
    assert taken["owner_session"] == "session-b"
    assert taken["history"][-1]["action"] == "override"
    assert taken["history"][-1]["approved_by"] == "user"

    done = marker.complete_issue(
        tmp_path, issue_id, session="session-b", resolution="闭环", evidence=["真实复验"]
    )
    assert done["status"] == "completed"

    with pytest.raises(marker.MarkerError, match="session-a"):
        followup.override_issue(
            tmp_path, issue_id, old_session="session-a", new_session="session-c",
            reason="再抢", approved_by="user",
        )
