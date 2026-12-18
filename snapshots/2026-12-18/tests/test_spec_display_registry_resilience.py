"""P388: spec confirmation rendering must tolerate partially bad LLM JSON.

A single malformed nested ledger row, non-list expansion metadata or a
non-numeric completeness score must not abort the project-creation confirmation
message.  Valid fields and section ordering keep their existing output.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.spec_display_registry import (
    SpecDisplayRegistry,
    SpecField,
    SpecSection,
)

ERR_BOOM = "boom"


@pytest.fixture
def registry() -> SpecDisplayRegistry:
    return SpecDisplayRegistry()


def test_build_display_rejects_non_mapping(registry: SpecDisplayRegistry) -> None:
    assert "设定数据不可用" in registry.build_display(cast(Any, None), "标题")
    assert "设定数据不可用" in registry.build_display(cast(Any, []), "标题")


def test_build_display_with_malformed_expansion_metadata(registry: SpecDisplayRegistry) -> None:
    spec: dict[str, Any] = {
        "title": "测试书",
        "_expansion_result": {
            "attempted": True,
            "failed": True,
            "filled_fields": None,
            "missing_before": ["genre", None, 7],
        },
    }
    message = registry.build_display(spec, "确认")
    assert "测试书" in message
    assert "自动补全" in message


def test_list_render_bad_max_items_and_scalar_value(registry: SpecDisplayRegistry) -> None:
    field = SpecField(key="tags", section="core", display_label="标签", is_list=True, max_items=None)
    line = registry._render_field(field, {"tags": ["a", None, 3]})
    assert line is not None
    assert "a" in line

    field.max_items = cast(Any, "bad")
    line = registry._render_field(field, {"tags": ["a", "b"]})
    assert line is not None

    field.max_items = 0
    line = registry._render_field(field, {"tags": ["a", "b"]})
    assert line is not None
    assert "另有 2 条" in line

    # is_list=True but scalar value: fall back to normal text, not crash.
    field.max_items = 3
    assert registry._render_field(field, {"tags": "a,b"}) is not None


def test_unknown_field_non_string_keys(registry: SpecDisplayRegistry) -> None:
    message = registry.build_display(cast(Any, {7: "x", "title": "书名", "_private": 1}), "确认")
    assert "书名" in message


def test_dynamic_groups_bad_rows(registry: SpecDisplayRegistry) -> None:
    spec = {
        "dynamic_setting_groups": [
            None,
            7,
            {"category": "势力", "items": [None, {"content": "宗门"}, 9], "count": "bad"},
        ]
    }
    rendered = registry._render_dynamic_groups(spec)
    assert rendered is not None
    assert "宗门" in rendered


def test_setting_ledger_bad_rows(registry: SpecDisplayRegistry) -> None:
    spec = {
        "setting_ledger": {
            "setting_cards": [None, 7, {"name": "甲", "summary": "剑修"}],
            "surface_settings": [None, {"content": "表"}, "文字"],
            "deep_settings": ["bad", {"content": "里", "reveal_timing": "后期"}],
            "writing_requirements": [None, {"specific_instruction": "克制"}],
            "user_requested_supplements": [7, {"requested_area": "感情线"}],
            "generation_policy": {"allow_assistant_supplement": 1},
        }
    }
    rendered = registry._render_setting_ledger(spec)
    assert rendered is not None
    assert "剑修" in rendered
    assert "里" in rendered
    assert "克制" in rendered


def test_completeness_bad_score_and_bar_bounds(registry: SpecDisplayRegistry) -> None:
    assert registry._render_completeness({"completeness_score": "bad"}) is None
    assert registry._render_completeness({"completeness_score": None, "missing_dimensions": None}) is None
    high = registry._render_completeness({"completeness_score": 7})
    assert high is not None
    assert "100%" in high
    low = registry._render_completeness({"completeness_score": -3})
    assert low is not None
    assert "0%" in low
    nan = registry._render_completeness({"completeness_score": float("nan")})
    assert nan is None


def test_organized_settings_bad_groups(registry: SpecDisplayRegistry) -> None:
    spec = {"organized_settings": {"groups": [None, 3, {"group_name": "人物", "settings": "bad"}]}}
    rendered = registry._render_organized_settings(spec)
    assert rendered is not None
    assert "人物" in rendered


def test_section_callback_exception_does_not_abort(registry: SpecDisplayRegistry) -> None:
    def boom(spec: dict[str, Any]) -> bool:
        raise RuntimeError(ERR_BOOM)

    registry.register_section(SpecSection(section_id="bad", title="坏区块", condition=boom))
    message = registry.build_display({"title": "正常书"}, "确认")
    assert "正常书" in message
    assert "坏区块" not in message
