"""ai_controller 巨型文件拆分：职责模块边界与等价行为契约。"""

from __future__ import annotations

from typing import Any

import core.ai_controller as ac
from core import ai_controller_creation_helpers as creation
from core import ai_controller_demand_helpers as demand
from core import ai_controller_history_helpers as history
from core import ai_controller_outline_helpers as outline
from core import ai_controller_spec_helpers as spec


def test_leaf_helpers_live_in_single_responsibility_modules() -> None:
    assert ac._safe_int.__module__ == creation.__name__
    assert ac._infer_genre_from_prompt.__module__ == creation.__name__
    assert ac._extract_dynamic_settings_from_history.__module__ == history.__name__
    assert history._split_setting_sentences.__module__ == history.__name__
    assert ac._audit_outline_requirement_coverage.__module__ == outline.__name__
    assert outline._flatten_outline_text.__module__ == outline.__name__
    assert outline._build_fallback_initial_states.__module__ == outline.__name__


def test_safe_int_keeps_wan_w_range_and_plain_formats() -> None:
    assert ac._safe_int("10万字", 1) == 100000
    assert creation._safe_int_str_tail("5.5w", 1) == 55000
    assert ac._safe_int("80000-95000", 1) == 80000
    assert ac._safe_int("约 3000 字", 1) == 3000
    assert ac._safe_int(None, 2500) == 2500


def test_genre_and_minimal_creation_defaults_remain_compatible() -> None:
    assert ac._match_explicit_genre_label("题材：悬疑探秘", ("悬疑", "玄幻")) == "悬疑"
    assert ac._generate_default_protagonist_name("玄幻") == "林澈"
    merged = ac._merge_minimal_creation_defaults(
        {"main_character": "林澈", "total_word_count": "10万字", "words_per_chapter": 2500},
        "写一本玄幻小说",
    )
    assert merged["total_word_count"] == 100000
    assert merged["words_per_chapter"] == 2500
    assert merged["title"]
    assert merged["setting_ledger"]["setting_cards"]
    assert merged["generation_policy"]["allow_assistant_supplement"] is True


def test_history_setting_extraction_override_and_merge() -> None:
    dynamic = ac._extract_dynamic_settings_from_history(
        "主角改叫沈烬，文风要简洁。",
        [
            {"role": "assistant", "content": "主角叫林澈。"},
            {"role": "user", "content": "就按这个"},
        ],
    )
    assert dynamic["all_extracted_settings"]
    assert dynamic["active_settings"]
    assert dynamic["superseded_settings"]
    spec = ac._merge_dynamic_history_settings({"core_details": []}, dynamic)
    assert spec["active_settings"] == dynamic["active_settings"]
    assert spec["setting_ledger"]["surface_settings"]


def test_outline_requirement_coverage_and_forbidden_detection() -> None:
    plan = {
        "active_settings": [{"content": "战斗必须有代价", "evidence": "u1"}],
        "core_details": ["主角记忆税"],
        "forbidden_settings": ["后宫"],
    }
    good_outline = {
        "volume": [
            {"chapter": "战斗必须有代价，胜利伴随受伤。"},
            {"chapter": "主角记忆税发作。"},
        ]
    }
    result = ac._audit_outline_requirement_coverage(good_outline, plan)
    assert result["required_count"] >= 2
    assert result["coverage_ratio"] > 0
    assert isinstance(result["passed"], bool)
    forbidden = ac._audit_outline_requirement_coverage(
        {"chapters": ["主角建立后宫势力"]},
        {"forbidden_settings": ["后宫"], "active_settings": [], "core_details": []},
    )
    assert forbidden["forbidden_violations"] == ["后宫"]


def test_forbidden_detection_distinguishes_negated_mentions_from_positive_use() -> None:
    plan = {"forbidden_settings": ["后宫"], "active_settings": [], "core_details": []}

    for text in ("本章不写后宫，主角专注查案。", "主角拒绝后宫提议，独自离开。"):
        result = ac._audit_outline_requirement_coverage({"chapters": [text]}, plan)
        assert result["forbidden_violations"] == [], text

    for text in (
        "主角建立后宫势力。",
        "本章不写后宫，但主角随后建立后宫。",
        "主角不能阻止后宫建立。",
        "并非没有后宫。",
    ):
        result = ac._audit_outline_requirement_coverage({"chapters": [text]}, plan)
        assert result["forbidden_violations"] == ["后宫"], text


def test_fallback_initial_states_shape() -> None:
    state = outline._build_fallback_initial_states(
        {"main_character": "沈烬", "genre": "玄幻", "world_type": "九州"}
    )
    assert state["character"]["name"] == "沈烬"
    assert state["character"]["id"] == "char_main"
    assert state["world"]["name"] == "九州"
    assert state["world"]["current_time"]


def test_startup_lifecycle_mixin_is_actually_inherited() -> None:
    from core.ai_controller_startup_lifecycle import AIStartupLifecycleMixin
    assert AIStartupLifecycleMixin in ac.AIController.__mro__
    assert ac.AIController.shutdown.__qualname__.startswith("AIStartupLifecycleMixin")


def test_demand_and_spec_helpers_keep_legacy_entrypoints() -> None:
    assert ac._word_count_target_consume.__module__ == demand.__name__
    assert ac._pre_intent_demand_route.__module__ == demand.__name__
    assert ac._iter_fast_path_spec.__module__ == spec.__name__
    assert ac._iter_merge_str_fields.__module__ == spec.__name__

    class Planner:
        def __init__(self):
            self.plan = {"task_id": "t1", "total_word_count": 100000}

        def get_plan(self, task_id):
            return dict(self.plan)

        def _save_plan(self, plan):
            self.plan = dict(plan)

    planner = Planner()
    logs = []
    controller: Any = type("C", (), {})()
    controller.current_task_id = "t1"
    controller.task_planner = planner
    controller.current_project_dir_path = ""
    controller._log = lambda *a, **k: logs.append(str(a[0]))
    assert ac._word_count_target_consume(controller, {"word_count": 300000}) is True
    assert planner.plan["total_word_count"] == 300000
    assert demand._demand_result_lines([
        {"type": "setting_change", "status": "done"},
        {"type": "genre_shift", "status": "skipped"},
    ]) == ["✅ setting_change 已完成", "⏸️ genre_shift 因前置动作未完成而未执行"]
