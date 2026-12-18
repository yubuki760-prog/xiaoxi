"""题材_作品_<id> 是目录别名，恢复时必须绑定后缀真实 project_id。"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin
from core.authoritative_path_engine import sanitize_project_id
from core.project_creation_service import CreationApplicationService


def test_standard_directory_alias_returns_real_suffix():
    assert sanitize_project_id("玄幻_作品_f2eaf87f1ed2") == "f2eaf87f1ed2"
    assert sanitize_project_id("都市作品_abc123") == "abc123"


def test_absolute_standard_directory_alias_returns_suffix(tmp_path: Path):
    path = tmp_path / "novel_projects" / "悬疑_作品_abc123"
    assert sanitize_project_id(str(path)) == "abc123"


def test_plain_id_is_unchanged():
    assert sanitize_project_id("f2eaf87f1ed2") == "f2eaf87f1ed2"


def test_recovered_task_binds_real_suffix():
    ports = SimpleNamespace(
        current_task_id="",
        current_project_id="",
        _log=lambda *_args, **_kwargs: None,
        _restore_status_privileged=None,
        _set_task_status=lambda _status: None,
        _pending_stage=None,
    )
    service = object.__new__(CreationApplicationService)
    cast(Any, service).ports = ports

    service._activate_recovered_task({
        "task_id": "task-1",
        "project_dir": "玄幻_作品_f2eaf87f1ed2",
        "project_id": "f2eaf87f1ed2",
    })

    assert ports.current_task_id == "task-1"
    assert ports.current_project_id == "f2eaf87f1ed2"


@pytest.mark.parametrize("include_project_id", [True, False])
def test_psm_recovery_prefers_real_id_and_loads_resolved_directory(
    tmp_path, monkeypatch, include_project_id
):
    from core import authoritative_path_engine

    real_dir = tmp_path / "novel_projects" / "悬疑_作品_abc123"
    real_dir.mkdir(parents=True)
    monkeypatch.setattr(authoritative_path_engine, "NOVEL_PROJECTS_DIR", str(tmp_path / "novel_projects"))
    calls: list[str] = []
    info: dict[str, Any] = {}

    class PSM:
        recovery_required = False

        def load_state(self, project_id):
            calls.append(project_id)
            return True

        def set_project_info(self, **kwargs):
            info.update(kwargs)

        def get_status(self):
            return "loaded"

    host = object.__new__(AIProjectStateSyncMixin)
    host.project_state = PSM()
    host._log = lambda *_args, **_kwargs: None
    host._psm_apply_recovered_progress = lambda _task: None
    active = {
        "task_id": "task-psm",
        "project_dir": "悬疑_作品_abc123",
    }
    if include_project_id:
        active["project_id"] = "abc123"

    host._psm_apply_active_task(active)

    assert calls == [str(real_dir)]
    assert info["project_id"] == "abc123"
    assert info["project_dir"] == str(real_dir)
