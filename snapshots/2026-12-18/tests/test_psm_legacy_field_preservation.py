"""PSM 提交不得静默丢弃旧工程中的未建模字段（章节快照/持久化元数据/未来字段）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import project_state_manager as psm_module
from core.project_state_manager import ProjectStateManager


@pytest.fixture
def manager(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    instance = ProjectStateManager()
    instance.initialize()
    monkeypatch.setattr(instance, "_sync_to_state_bus_locked", lambda: None)
    instance.set_project_info(project_id="p-legacy", task_id="t-1", source="test")
    yield instance
    ProjectStateManager.reset_instance_for_test()


def test_progress_commit_preserves_unknown_legacy_fields(manager):
    state_path = Path(manager._state_file_path("p-legacy"))
    legacy = json.loads(state_path.read_text(encoding="utf-8"))
    legacy.update({
        "total_chapters": 10,
        "last_generated_chapter": 18,
        "last_chapter_title": "第18章 标题",
        "_persistence_version": "1.0.0",
        "future_operator_note": {"kept": True},
    })
    state_path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
    assert manager.load_state("p-legacy")

    manager.set_progress(total_chapters=20, source="book_run_plan_reconciliation")

    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["total_chapters"] == 20
    assert saved["last_generated_chapter"] == 18
    assert saved["last_chapter_title"] == "第18章 标题"
    assert saved["_persistence_version"] == "1.0.0"
    assert saved["future_operator_note"] == {"kept": True}


def test_corrupt_disk_state_blocks_overwrite(manager):
    """磁盘原文不可解析时不得用内存空快照覆盖，显式失败。"""
    state_path = Path(manager._state_file_path("p-legacy"))
    state_path.write_text("{not-json", encoding="utf-8")

    assert manager._persist_locked() is False
    assert state_path.read_text(encoding="utf-8") == "{not-json"
