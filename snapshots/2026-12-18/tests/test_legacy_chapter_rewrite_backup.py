"""Chapter rewrite must preserve the original before destructive cleanup."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, cast

import pytest

from core.ai_controller_chapter_support import _delete_chapter_dirs


class Controller:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def _log(self, message: str, level: str = "INFO") -> None:
        self.last_level = level
        self.messages.append(message)


def _chapter(project: Path, number: int = 3) -> Path:
    directory = project / "02_章节" / f"第{number:03d}章"
    directory.mkdir(parents=True)
    (directory / "正文.md").write_text("原始正文", encoding="utf-8")
    (directory / "章节备注.json").write_text('{"note": "保留"}', encoding="utf-8")
    return directory


def test_delete_backs_up_entire_chapter_before_removal(tmp_path: Path) -> None:
    chapter = _chapter(tmp_path)

    deleted = _delete_chapter_dirs(Controller(), str(tmp_path), [3])

    assert deleted == 1
    assert not chapter.exists()
    backups = list((tmp_path / "system" / "backups" / "chapter_rewrite").rglob("正文.md"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "原始正文"
    assert (backups[0].parent / "章节备注.json").is_file()


def test_backup_failure_prevents_all_deletion(tmp_path: Path, monkeypatch) -> None:
    chapter = _chapter(tmp_path)

    def fail_copy(*_args, **_kwargs):
        message = "disk full"
        raise OSError(message)

    monkeypatch.setattr("core.ai_controller_chapter_support.shutil.copytree", fail_copy)

    expected = "备份失败"
    with pytest.raises(OSError, match=expected):
        _delete_chapter_dirs(Controller(), str(tmp_path), [3])

    assert (chapter / "正文.md").read_text(encoding="utf-8") == "原始正文"


def test_later_backup_failure_does_not_delete_earlier_chapter(tmp_path: Path, monkeypatch) -> None:
    first = _chapter(tmp_path, 2)
    second = _chapter(tmp_path, 3)
    original_copytree = shutil.copytree

    def fail_second(source, destination, **kwargs):
        if Path(source).name == "第003章":
            message = "disk full"
            raise OSError(message)
        return original_copytree(source, destination, **kwargs)

    monkeypatch.setattr("core.ai_controller_chapter_support.shutil.copytree", fail_second)

    with pytest.raises(OSError, match="备份失败"):
        _delete_chapter_dirs(Controller(), str(tmp_path), [2, 3])

    assert (first / "正文.md").is_file()
    assert (second / "正文.md").is_file()


def test_invalid_chapter_number_is_rejected_before_delete(tmp_path: Path) -> None:
    expected = "章节号"
    with pytest.raises(ValueError, match=expected):
        _delete_chapter_dirs(Controller(), str(tmp_path), ["../../outside"])


def _rewrite_controller(tmp_path: Path) -> Any:
    controller = cast(Any, Controller())
    controller.current_task_id = "task-1"
    controller.current_intent_params = {"target_chapters": [3]}
    controller.task_planner = type("Planner", (), {
        "get_plan": lambda self, task_id: {"task_id": task_id, "project_dir": str(tmp_path)},
    })()
    controller.creation_allowed = True
    controller._sync_writing_readiness = lambda _task_plan: None
    controller._fallback_grant_writing_access = lambda _task_plan: None
    return controller


def test_rewrite_handler_aborts_without_generation_when_backup_fails(tmp_path: Path, monkeypatch) -> None:
    from core.ai_controller import AIController

    chapter = _chapter(tmp_path)
    controller = _rewrite_controller(tmp_path)
    monkeypatch.setattr(
        "core.writing_authorization_runtime.prepare_generation_authorization",
        lambda _controller, _task_plan: None,
    )
    generated = []
    controller._handle_chapter_writing = lambda *_args, **_kwargs: generated.append("called")

    def fail_copy(*_args, **_kwargs):
        message = "disk full"
        raise OSError(message)

    monkeypatch.setattr("core.ai_controller_chapter_support.shutil.copytree", fail_copy)
    result = AIController._handle_chapter_rewrite(controller, "重写第3章", None)

    assert result["action"] == "chat"
    assert "中止" in result["explanation"]
    assert generated == []
    assert (chapter / "正文.md").is_file()


def test_rewrite_authorization_denied_keeps_original_chapters(tmp_path: Path, monkeypatch) -> None:
    from core.ai_controller import AIController

    chapter = _chapter(tmp_path)
    controller = _rewrite_controller(tmp_path)
    denial = {"action": "chat", "status": "authorization_denied", "explanation": "❌ 写作授权未通过。"}
    generated = []

    def fake_writing(*_args, **_kwargs):
        generated.append("called")
        return dict(denial)

    controller._handle_chapter_writing = fake_writing
    monkeypatch.setattr(
        "core.writing_authorization_runtime.prepare_generation_authorization",
        lambda _controller, _task_plan: dict(denial),
    )

    result = AIController._handle_chapter_rewrite(controller, "重写第3章", None)

    assert result["status"] == "authorization_denied"
    assert generated == []
    assert (chapter / "正文.md").read_text(encoding="utf-8") == "原始正文"


def test_rewrite_generation_failure_restores_missing_chapters(tmp_path: Path, monkeypatch) -> None:
    from core.ai_controller import AIController

    chapter = _chapter(tmp_path)
    controller = _rewrite_controller(tmp_path)
    controller._handle_chapter_writing = lambda *_args, **_kwargs: {
        "action": "chat", "status": "error", "explanation": "❌ 生成失败",
    }
    monkeypatch.setattr(
        "core.writing_authorization_runtime.prepare_generation_authorization",
        lambda _controller, _task_plan: None,
    )

    result = AIController._handle_chapter_rewrite(controller, "重写第3章", None)

    assert result["status"] == "error"
    assert result["rewrite_restored_chapters"] == [3]
    assert (chapter / "正文.md").read_text(encoding="utf-8") == "原始正文"
