from __future__ import annotations

import json

import pytest

from core.enhanced_outline_generator import EnhancedOutlineGenerator


class _OutlineManager:
    def __init__(self, root):
        self.path = root / "outline.json"

    def get_outline_path(self, task_id):
        return str(self.path)


class _Planner:
    def __init__(self):
        self.calls = []

    def update_plan_status(self, *args, **kwargs):
        self.calls.append((args, kwargs))


class _Controller:
    def __init__(self, root):
        self.outline_manager = _OutlineManager(root)
        self.task_planner = _Planner()
        self.logs = []

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))


def _outline(**overrides):
    value = {
        "title": "测试小说",
        "genre": "悬疑",
        "chapters": [{"title": "第一章", "summary": "开端"}],
    }
    value.update(overrides)
    return value


@pytest.mark.parametrize("declared", ["无法解析", 0, -3, float("nan"), 10**1000, {}, []])
def test_invalid_declared_total_chapters_falls_back_to_actual_count(tmp_path, declared):
    controller = _Controller(tmp_path)
    generator = EnhancedOutlineGenerator(controller)
    task_plan = {"task_id": "t1", "total_chapters": 80}

    result = generator._finalize_success(task_plan, _outline(total_chapters=declared), "t1")

    assert result["action"] == "outline_generated"
    assert task_plan["total_chapters"] == 1
    assert json.loads(controller.outline_manager.path.read_text(encoding="utf-8"))["title"] == "测试小说"


@pytest.mark.parametrize("words", ["bad", 0, -100, float("inf"), 10**1000])
def test_invalid_words_per_chapter_preserves_existing_plan_value(tmp_path, words):
    controller = _Controller(tmp_path)
    generator = EnhancedOutlineGenerator(controller)
    task_plan = {"task_id": "t1", "words_per_chapter": 3000}

    generator._finalize_success(task_plan, _outline(words_per_chapter=words), "t1")

    assert task_plan["words_per_chapter"] == 3000


def test_valid_declared_counts_are_normalized_to_positive_integers(tmp_path):
    controller = _Controller(tmp_path)
    generator = EnhancedOutlineGenerator(controller)
    task_plan = {"task_id": "t1"}

    result = generator._finalize_success(
        task_plan, _outline(total_chapters="120章", words_per_chapter="约3000字"), "t1",
    )

    assert result["action"] == "outline_generated"
    assert task_plan["total_chapters"] == 120
    assert task_plan["words_per_chapter"] == 3000
    written = json.loads(controller.outline_manager.path.read_text(encoding="utf-8"))
    assert written["total_chapters"] == 120
    assert written["words_per_chapter"] == 3000
