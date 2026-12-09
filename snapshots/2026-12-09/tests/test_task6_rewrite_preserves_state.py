"""Task6：强制重写不得删除章节状态、不可变候选或用户产物。"""

from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin


def test_force_overwrite_preserves_system_state_and_user_files(tmp_path):
    chapter_dir = tmp_path / "02_章节" / "第001章"
    system_dir = chapter_dir / "system"
    candidates = system_dir / "candidates"
    candidates.mkdir(parents=True)
    state = system_dir / "state.json"
    state.write_text('{"version": 7}', encoding="utf-8")
    candidate = candidates / "old.md"
    candidate.write_text("旧候选", encoding="utf-8")
    body = chapter_dir / "正文.md"
    body.write_text("旧正文", encoding="utf-8")

    ctrl = SimpleNamespace(
        _chapter_exists=lambda plan, chapter: True,
        _log=lambda *args, **kwargs: None,
        progress_tracker=None,
    )
    result = AIControllerHelperMixin._gcb_skip_or_delete_existing(
        ctrl, "task", {"project_dir": str(tmp_path)}, 1, str(tmp_path), True,
    )

    assert result is False
    assert state.is_file() and state.read_text(encoding="utf-8") == '{"version": 7}'
    assert candidate.is_file() and candidate.read_text(encoding="utf-8") == "旧候选"
    assert body.is_file(), "旧正文应保留到新候选提交，不得先删除"
