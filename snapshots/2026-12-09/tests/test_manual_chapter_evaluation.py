"""Task 11：手动评估复用统一 outline context，缺失检查显式 unverified。"""

from __future__ import annotations

from core.ai_controller import _chapter_eval_inspect, _chapter_eval_unverifiable_text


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
        self._log = lambda *args, **kwargs: None


def test_manual_evaluation_passes_real_outline_data() -> None:
    outline = {"chapters": [{"chapter_num": 1, "summary": "大纲"}]}
    host = _Host(outline)
    result, error = _chapter_eval_inspect(host, "正文", 1, {"task_id": "t1", "project_dir": ""})
    assert error == "" and result["score"] == 88
    assert host.quality_inspector.kwargs["outline_data"] is outline
    assert host.outline_manager.requested == ["t1"]


def test_missing_outline_is_not_a_failed_quality_verdict() -> None:
    host = _Host(None)
    result, error = _chapter_eval_inspect(host, "正文", 1, {"task_id": "t1"})
    assert error == ""
    assert result["_outline_skipped"] is True
    text = _chapter_eval_unverifiable_text(result)
    assert "未验证" in text and "timeline" in text


def test_unverifiable_checks_are_visible_in_feedback() -> None:
    text = _chapter_eval_unverifiable_text({"unverifiable_checks": ["world", "foreshadow"]})
    assert "world" in text and "foreshadow" in text
    assert _chapter_eval_unverifiable_text({}) == ""
