"""Task 11：手动评估复用统一 outline context，缺失检查显式 unverified。"""

from __future__ import annotations

from typing import cast

import pytest

from core.ai_controller import _chapter_eval_inspect, _chapter_eval_unverifiable_text
from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin


class _Inspector:
    def __init__(self):
        self.kwargs = {}

    def inspect_chapter(self, content, chapter_num, quality_rules, task_plan, outline_data=None):
        self.kwargs = {
            "content": content, "chapter_num": chapter_num,
            "quality_rules": quality_rules, "task_plan": task_plan,
            "outline_data": outline_data,
        }
        return {"score": 88, "issues": [], "unverifiable_checks": ["timeline"]}


class _OutlineManager:
    def __init__(self, outline):
        self.outline = outline
        self.requested = []

    def get_outline(self, task_id):
        self.requested.append(task_id)
        return self.outline


class _Host:
    def __init__(self, outline):
        self.quality_inspector = _Inspector()
        self.outline_manager = _OutlineManager(outline)
        self.current_task_id = "t1"
        self._log = lambda *_args, **_kwargs: None


def test_manual_evaluation_passes_real_outline_data() -> None:
    outline = {"chapters": [{"chapter_num": 1, "summary": "大纲"}]}
    host = _Host(outline)
    result, error = _chapter_eval_inspect(host, "正文", 1, {"task_id": "t1", "project_dir": ""})
    assert error == ""
    assert result["score"] == 88
    assert host.quality_inspector.kwargs["outline_data"] is outline
    assert host.outline_manager.requested == ["t1"]


def test_missing_outline_is_not_a_failed_quality_verdict() -> None:
    host = _Host(None)
    result, error = _chapter_eval_inspect(host, "正文", 1, {"task_id": "t1"})
    assert error == ""
    assert result["_outline_skipped"] is True
    text = _chapter_eval_unverifiable_text(result)
    assert "未验证" in text
    assert "timeline" in text


def test_unverifiable_checks_are_visible_in_feedback() -> None:
    text = _chapter_eval_unverifiable_text({"unverifiable_checks": ["world", "foreshadow"]})
    assert "world" in text
    assert "foreshadow" in text
    assert _chapter_eval_unverifiable_text({}) == ""


class _EvaluationHost:
    def __init__(self):
        self.current_task_id = "t1"
        self.current_intent_params = {}

    def _log(self, *_args, **_kwargs):
        pass

    def _get_current_task_id(self):
        return self.current_task_id

    def _resolve_latest_project_chapter(self):
        return None

    def _evaluate_pasted_text(self, text):
        message = "unexpected pasted-text route"
        raise AssertionError(message)

    def _chapter_eval_narrative_context(self):
        return ""


def _run_evaluation(monkeypatch, bodies, errors):
    host = _EvaluationHost()
    monkeypatch.setattr(
        "core.ai_controller_chapter_actions_mixin._chapter_eval_read_body",
        lambda _project, number: (bodies.get(number), errors.get(number, "")),
    )
    monkeypatch.setattr(
        "core.ai_controller_chapter_actions_mixin._chapter_eval_load_task_plan",
        lambda _host, _task_id: {"project_dir": ""},
    )
    monkeypatch.setattr(
        "core.ai_controller_chapter_actions_mixin._chapter_eval_inspect",
        lambda _host, _content, number, _plan: (
            ({"score": 80}, "") if number not in errors else (None, errors[number])
        ),
    )
    monkeypatch.setattr(
        "core.ai_controller_chapter_actions_mixin._chapter_eval_quality_summary", lambda: "",
    )
    controller = cast(AIChapterActionHandlerMixin, host)
    return AIChapterActionHandlerMixin._handle_chapter_evaluation(
        controller, "评估第1、2章", params={"target_chapters": [1, 2]},
    )


@pytest.mark.parametrize("errors", [{1: "缺失", 2: "缺失"}, {1: "异常", 2: "异常"}])
def test_all_chapters_unevaluated_returns_failed(monkeypatch, errors):
    result = _run_evaluation(monkeypatch, {}, errors)
    assert result["status"] == "failed"
    assert result["ok"] is False
    assert result["evaluated_count"] == 0
    assert result["failed_chapters"] == [1, 2]


def test_partial_evaluation_returns_partial_and_failed_chapters(monkeypatch):
    result = _run_evaluation(monkeypatch, {1: "正文"}, {2: "缺失"})
    assert result["status"] == "partial"
    assert result["evaluated_count"] == 1
    assert result["failed_chapters"] == [2]


def test_all_chapters_evaluated_returns_success(monkeypatch):
    result = _run_evaluation(monkeypatch, {1: "正文", 2: "正文"}, {})
    assert result["status"] == "completed"
    assert result["ok"] is True
    assert result["evaluated_count"] == 2
    assert result["failed_chapters"] == []


# GI-20261216-223410：accepted 候选可恢复时，评估读正文不得误报“文件不存在，跳过”。
# eval_read_body 回归（GI-223410）已按职责外移至 tests/test_manual_eval_read_body.py
