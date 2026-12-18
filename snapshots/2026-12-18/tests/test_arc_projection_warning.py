"""accepted 后六件套失败必须显式暴露，不得静默伪装完整提交。"""
from __future__ import annotations

from core.ai_controller_helpers import AIControllerHelperMixin


def test_six_piece_helper_returns_false_when_subscriber_rejects(tmp_path, monkeypatch):
    from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

    monkeypatch.setattr(ChapterPersistenceSubscriber, "on_chapter_generated", lambda self, **kwargs: False)
    plan = {"project_dir": str(tmp_path)}
    ok = AIControllerHelperMixin._gcba_persist_six_piece(
        plan, 1, "正文", "摘要", {}, {"passed": True},
    )
    assert ok is False


def test_six_piece_helper_returns_false_on_exception(tmp_path, monkeypatch):
    from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

    def boom(self, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(ChapterPersistenceSubscriber, "on_chapter_generated", boom)
    plan = {"project_dir": str(tmp_path)}
    ok = AIControllerHelperMixin._gcba_persist_six_piece(
        plan, 1, "正文", "摘要", {}, {"passed": True},
    )
    assert ok is False
