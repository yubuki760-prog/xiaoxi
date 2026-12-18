from __future__ import annotations

import json

from core import outline_project_paths_mixin as module
from core.outline_project_paths_mixin import OutlineProjectPathsMixin


class _PathsHarness(OutlineProjectPathsMixin):
    def __init__(self):
        self.logs = []
        self.sanitize_calls = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _sanitize_project_id_checked(self, pid: str, source: str, task_id=None, warn_context=None):
        self.sanitize_calls.append(pid)
        return pid if pid != "bad" else None


def _plan(tmp_path, monkeypatch, payload):
    tracking = tmp_path / "tracking"
    plans = tracking / "plans"
    plans.mkdir(parents=True)
    (plans / "task.json").write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "TASK_TRACKING_DIR", str(tracking))


def test_non_string_project_id_falls_back_without_exception_path(tmp_path, monkeypatch):
    _plan(tmp_path, monkeypatch, {"project_id": 123})
    harness = _PathsHarness()

    result = harness._resolve_project_id("task", fallback="valid_fallback")

    assert result == "valid_fallback"
    assert harness.sanitize_calls == ["valid_fallback"]


def test_proj_task_placeholder_is_ignored(tmp_path, monkeypatch):
    _plan(tmp_path, monkeypatch, {"project_id": "proj_task_123"})
    harness = _PathsHarness()

    assert harness._resolve_project_id("task") == "invalid_project"
    assert harness.sanitize_calls == []


def test_valid_string_project_id_is_sanitized(tmp_path, monkeypatch):
    _plan(tmp_path, monkeypatch, {"project_id": "project-1"})
    harness = _PathsHarness()

    assert harness._resolve_project_id("task") == "project-1"
    assert harness.sanitize_calls == ["project-1"]
