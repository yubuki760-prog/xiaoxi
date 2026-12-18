"""Task 2a：数值来源/证据、原文保真与旧数据来源迁移。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from core.spec_schema import (
    annotate_legacy_numeric_sources,
    extract_colloquial_counts_with_evidence,
)


def test_direct_hits_are_explicit_and_third_value_is_derived() -> None:
    result = extract_colloquial_counts_with_evidence(
        "大概 2 章就行，每章 2000 字左右"
    )

    assert result["counts"] == {
        "total_chapters": 2,
        "words_per_chapter": 2000,
        "total_word_count": 4000,
    }
    sources = result["sources"]
    assert sources["total_chapters"]["source"] == "user_explicit"
    assert sources["words_per_chapter"]["source"] == "user_explicit"
    assert sources["total_word_count"]["source"] == "derived"
    assert sources["total_word_count"]["derived_from"] == [
        "total_chapters", "words_per_chapter",
    ]
    assert sources["total_word_count"]["formula"] == "total_chapters * words_per_chapter"
    assert "2 章" in sources["total_chapters"]["evidence"]
    assert "每章 2000 字" in sources["words_per_chapter"]["evidence"]


def test_total_and_chapters_derive_only_words_per_chapter() -> None:
    result = extract_colloquial_counts_with_evidence("共 10 章，总共 20000 字")

    assert result["counts"]["words_per_chapter"] == 2000
    assert result["sources"]["total_word_count"]["source"] == "user_explicit"
    assert result["sources"]["total_chapters"]["source"] == "user_explicit"
    assert result["sources"]["words_per_chapter"]["source"] == "derived"
    assert set(result["sources"]["words_per_chapter"]["derived_from"]) == {
        "total_word_count", "total_chapters",
    }


def test_total_with_change_verb_after_per_chapter_is_still_explicit() -> None:
    result = extract_colloquial_counts_with_evidence(
        "每章2000字，总字数改成50万"
    )

    assert result["counts"]["total_word_count"] == 500000
    assert result["counts"]["words_per_chapter"] == 2000
    assert result["sources"]["total_word_count"]["source"] == "user_explicit"
    assert result["sources"]["words_per_chapter"]["source"] == "user_explicit"


def test_one_direct_hit_is_not_treated_as_complete_plan() -> None:
    result = extract_colloquial_counts_with_evidence("写个 50 万字的长篇")

    assert result["counts"]["total_word_count"] == 500000
    assert result["sources"]["total_word_count"]["source"] == "user_explicit"
    assert "total_chapters" not in result["sources"]
    assert "words_per_chapter" not in result["sources"]


def test_legacy_plan_without_sources_is_unknown_not_explicit() -> None:
    spec = {"total_chapters": 30, "total_word_count": 100000}
    migrated = annotate_legacy_numeric_sources(spec)

    assert migrated["_schema_version"] >= 1
    for field in ("total_chapters", "total_word_count"):
        assert migrated["_number_sources"][field]["source"] == "unknown_legacy"
        assert migrated["_number_sources"][field]["locked"] is False
    # 不猜原文证据、不覆盖旧数值。
    assert migrated["total_chapters"] == 30
    assert migrated["total_word_count"] == 100000


def test_legacy_migration_is_idempotent_and_preserves_existing_sources() -> None:
    spec = {
        "total_chapters": 30,
        "total_word_count": 100000,
        "_number_sources": {
            "total_chapters": {"source": "user_explicit", "evidence": "共30章"}
        },
    }
    once = annotate_legacy_numeric_sources(spec)
    twice = annotate_legacy_numeric_sources(once)

    assert twice["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert twice["_number_sources"]["total_word_count"]["source"] == "unknown_legacy"
    assert twice == once


def test_long_original_prompt_is_persisted_in_full_by_task_planner(tmp_path: Path) -> None:
    from core.task_planner import TaskPlanner

    prompt = "写一个科幻故事。" + "后半段必须保留的设定：" + "空间站园丁在木卫二发现会唱歌的海藻。" * 40
    planner = TaskPlanner(project_dir=str(tmp_path))
    cast(Any, planner)._call_llm_parse = lambda _prompt: {
        "title": "测试", "total_chapters": 0, "words_per_chapter": 0,
    }

    plan = planner.parse_user_request(prompt)

    assert plan["original_prompt"] == prompt
    assert "会唱歌的海藻" in plan["original_prompt"]
    loaded = planner.get_plan(plan["task_id"])
    assert loaded["original_prompt"] == prompt


def test_llm_inferred_chapters_not_marked_explicit(tmp_path: Path) -> None:
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=str(tmp_path))
    cast(Any, planner)._call_llm_parse = lambda _prompt: {
        "title": "测试",
        "total_chapters": 10,
        "words_per_chapter": 2500,
    }

    plan = planner.parse_user_request("写一个有趣的故事")

    assert plan["total_chapters"] == 10
    assert plan["_number_sources"]["total_chapters"]["source"] == "inferred"
    assert plan["_number_sources"]["words_per_chapter"]["source"] == "inferred"
    assert plan["_number_sources"]["total_chapters"]["locked"] is False


def test_spec_merge_preserves_explicit_source_over_plan_inference() -> None:
    from core.ai_controller import AIController

    class _Planner:
        def _save_plan(self, plan):
            return None

    class _Controller:
        task_planner = _Planner()

        def _log(self, *args, **kwargs):
            return None

    spec = {
        "total_chapters": 2,
        "words_per_chapter": 2000,
        "total_word_count": 4000,
        "_derived_fields": ["total_word_count"],
        "_number_sources": {
            "total_chapters": {"source": "user_explicit", "locked": True},
            "words_per_chapter": {"source": "user_explicit", "locked": True},
            "total_word_count": {"source": "derived", "locked": False},
        },
    }
    task_plan = {
        "task_id": "t1",
        "total_chapters": 10,
        "_number_sources": {
            "total_chapters": {"source": "inferred", "locked": False},
        },
    }

    AIController._apc_merge_spec_into_task_plan(
        cast(Any, _Controller()), spec, task_plan, "t1",
    )

    assert task_plan["total_chapters"] == 2
    assert task_plan["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert task_plan["_number_sources"]["total_word_count"]["source"] == "derived"


def test_task_planner_prompt_does_not_instruct_default_ten() -> None:
    source = (PROJECT_ROOT / "core" / "task_planner.py").read_text(encoding="utf-8")
    assert "total_chapters 默认 10" not in source


PROJECT_ROOT = Path(__file__).resolve().parents[1]
