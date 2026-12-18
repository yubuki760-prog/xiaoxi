"""P310: ParsedDemand objects and dirty word counts must reach the plan update."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from core.ai_controller_demand_helpers import (
    _word_count_effect_key,
    _word_count_target_consume,
)
from core.user_demand_models import ParsedDemand


class _Planner:
    def __init__(self, plan: dict[str, Any]) -> None:
        self.plan = plan

    def get_plan(self, _task_id: str) -> dict[str, Any]:
        return self.plan

    def _save_plan(self, plan: dict[str, Any]) -> None:
        self.plan = plan


def _controller(plan: dict[str, Any]) -> SimpleNamespace:
    planner = _Planner(plan)
    return SimpleNamespace(
        current_task_id="task-1",
        task_planner=planner,
        current_project_dir_path="",
        _log=lambda *_a, **_k: None,
    )


def test_parsed_demand_target_word_count_is_consumed_without_project() -> None:
    plan = {"total_word_count": 100000, "project_dir": ""}
    controller = _controller(plan)
    demand = ParsedDemand(demand_id="d1", target_word_count=120000)

    assert _word_count_target_consume(controller, demand) is True
    assert plan["total_word_count"] == 120000
    assert _word_count_effect_key(demand, "task-1") == "d1:change_total_words"


def test_dirty_word_count_returns_false_not_raise() -> None:
    controller = _controller({"total_word_count": 1})

    for value in ("bad", None, float("nan"), -5, 0):
        # cast 仅用于让静态检查放行故意构造的运行时脏值，不改变入参。
        demand = ParsedDemand(target_word_count=cast(int, value))
        assert _word_count_target_consume(controller, demand) is False


def test_dict_demand_still_supports_word_count_alias() -> None:
    plan = {"total_word_count": 1}
    controller = _controller(plan)

    assert _word_count_target_consume(controller, {"word_count": "8万"}) is True
    assert plan["total_word_count"] == 80000


def test_per_chapter_word_count_does_not_overwrite_total() -> None:
    plan = {
        "total_word_count": 500000,
        "words_per_chapter": 3000,
        "total_chapters": 167,
        "project_dir": "",
    }
    controller = _controller(plan)
    demand = ParsedDemand(
        demand_id="per-chapter", raw_prompt="每章2000字", target_word_count=2000,
        field_sources={"words_per_chapter": {"source": "user_explicit", "locked": True}},
    )

    assert _word_count_target_consume(controller, demand) is True
    assert plan["words_per_chapter"] == 2000
    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 250


def test_per_chapter_prompt_without_field_sources_still_updates_width() -> None:
    plan = {
        "total_word_count": 500000, "words_per_chapter": 3000,
        "total_chapters": 167, "project_dir": "",
    }
    controller = _controller(plan)
    demand = ParsedDemand(raw_prompt="每章2000字", target_word_count=2000)

    assert _word_count_target_consume(controller, demand) is True
    assert plan["words_per_chapter"] == 2000
    assert plan["total_word_count"] == 500000


def test_derived_per_chapter_source_does_not_override_explicit_total() -> None:
    plan = {
        "total_word_count": 500000, "words_per_chapter": 5000,
        "total_chapters": 100, "project_dir": "",
    }
    controller = _controller(plan)
    demand = ParsedDemand(
        raw_prompt="总字数改成60万，共100章", target_word_count=600000,
        field_sources={
            "total_word_count": {"source": "user_explicit", "locked": True},
            "total_chapters": {"source": "user_explicit", "locked": True},
            "words_per_chapter": {"source": "derived", "locked": False},
        },
    )

    assert _word_count_target_consume(controller, demand) is True
    assert plan["total_word_count"] == 600000
    assert plan["total_chapters"] == 100


def test_explicit_total_word_count_still_changes_total() -> None:
    plan = {
        "total_word_count": 500000, "words_per_chapter": 3000,
        "total_chapters": 167, "project_dir": "",
    }
    controller = _controller(plan)
    demand = ParsedDemand(
        raw_prompt="把总字数改成40万", target_word_count=400000,
        field_sources={"total_word_count": {"source": "user_explicit", "locked": True}},
    )

    assert _word_count_target_consume(controller, demand) is True
    assert plan["total_word_count"] == 400000
    assert plan["words_per_chapter"] == 3000
