"""显式章节范围：假值拒绝、混合参数冲突与合法区间兼容。"""
from __future__ import annotations

import pytest

from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin as Actions
from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin


@pytest.mark.parametrize("kwargs", [
    {"start": 0}, {"end": 0}, {"chapter": 0}, {"start": ""}, {"end": False},
])
def test_explicit_chapter_range_rejects_explicit_falsy_values(kwargs):
    start, end, error = Actions._explicit_chapter_range(kwargs)
    assert start is None
    assert end is None
    assert error


@pytest.mark.parametrize("kwargs", [
    {"chapter": True}, {"start": True}, {"end": True}, {"chapter": 1.9},
    {"start": 2.5}, {"end": "1.9"}, {"chapter": float("inf")},
])
def test_non_integer_or_boolean_chapter_values_are_rejected(kwargs):
    start, end, error = Actions._explicit_chapter_range(kwargs)
    assert start is None
    assert end is None
    assert error


@pytest.mark.parametrize("kwargs", [
    {"chapter": 2.0}, {"start": "2", "end": "3"}, {"start": 2.0, "end": 3.0},
])
def test_integral_numeric_chapter_values_remain_valid(kwargs):
    start, end, error = Actions._explicit_chapter_range(kwargs)
    assert error == ""
    assert start == 2
    assert end == (3 if "end" in kwargs else 2)


@pytest.mark.parametrize("kwargs", [
    {"start": 5, "chapter": 9},
    {"end": 8, "chapter": 3},
    {"start": 5, "end": 8, "chapter": 9},
])
def test_mixed_chapter_range_conflicts_are_ambiguous(kwargs):
    start, end, error = Actions._resolve_batch_range(
        "写章节", kwargs, {"total_chapters": 100}, 100, 1,
    )
    assert start == end == 0
    assert error is not None
    assert error["status"] == "ambiguous_range"
    assert error["ok"] is False


def test_consistent_chapter_and_explicit_range_remains_valid():
    assert Actions._explicit_chapter_range(
        {"start": 5, "end": 8, "chapter": 5},
    ) == (5, 8, "")


def test_invalid_zero_is_rejected_before_ambiguous_conflict():
    start, end, error = Actions._resolve_batch_range(
        "写章节", {"start": 0, "chapter": 9}, {"total_chapters": 100}, 100, 1,
    )
    assert start == end == 0
    assert error is not None
    assert error["status"] == "invalid_range"


def test_none_remains_missing_and_out_of_plan_is_rejected():
    assert Actions._explicit_chapter_range({"start": None, "end": 3}) == (1, 3, "")
    assert Actions._explicit_chapter_range({"start": None}) == (1, 1, "")
    assert Actions._explicit_chapter_range({"end": None}) == (1, 1, "")
    assert Actions._explicit_chapter_range({}) == (None, None, "")
    start, end, error = Actions._resolve_batch_range(
        "全本", {"start": 2, "end": 41}, {"total_chapters": 40}, 40, 1,
    )
    assert start == end == 0
    assert error is not None
    assert error["status"] == "range_exceeds_plan"


class _WritingHost(Actions, AIOutlineActionMixin):
    _compute_chapter_range = AIOutlineActionMixin._compute_chapter_range
    creation_allowed = True

    def __init__(self, target, completed=0):
        self.current_intent_params = {"target_chapters": target} if target else {}
        self.completed = completed
        self.generation_calls = []

    def _log(self, *args, **kwargs):
        pass

    def _get_last_completed_chapter(self, _plan):
        return self.completed

    def _resolve_task_plan_for_writing(self):
        return {"task_id": "t1", "project_dir": "unused", "total_chapters": 10}

    def _maybe_redirect_batch_generation(self, *args, **kwargs):
        return False, None

    def _sync_writing_readiness(self, _plan, *args, **kwargs):
        pass

    def _fallback_grant_writing_access(self, _plan, *args, **kwargs):
        pass

    def _safe_int(self, value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _generate_chapters_batch(self, _plan, start, end, **kwargs):
        self.generation_calls.append((start, end))
        return {"action": "batch", "status": "accepted"}


@pytest.mark.parametrize("target", [[12], [8, 12], [11, 12]])
def test_writing_target_beyond_total_is_not_false_completed(monkeypatch, target):
    import core.writing_authorization_runtime as auth

    monkeypatch.setattr(auth, "prepare_generation_authorization", lambda *_: None)
    host = _WritingHost(target)

    result = host._handle_chapter_writing("写指定章节")

    assert result["status"] == "range_exceeds_plan"
    assert result["need_expand_outline"] is True
    assert host.generation_calls == []


def test_natural_completion_after_total_remains_completed(monkeypatch):
    import core.writing_authorization_runtime as auth

    monkeypatch.setattr(auth, "prepare_generation_authorization", lambda *_: None)
    host = _WritingHost([], completed=10)

    result = host._handle_chapter_writing("继续写")

    assert result["status"] == "completed"
    assert host.generation_calls == []
