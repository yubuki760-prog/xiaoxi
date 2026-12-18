"""P396: setting integrity checks never trust malformed task plans.

Validation, truncation and round-robin selection sit on the outline constraint
path.  Non-mapping plans, non-serializable items and zero-length selections must
fall back cleanly.  Valid required-field warnings and selection order remain.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.setting_integrity_manager import SettingIntegrityManager


@pytest.fixture
def manager() -> SettingIntegrityManager:
    return SettingIntegrityManager()


def test_validate_non_mapping(manager: SettingIntegrityManager) -> None:
    result = manager.validate_task_plan_integrity(cast(Any, None))
    assert result["valid"] is False
    assert "issues" in result
    assert result["core_details_count"] == 0


def test_validate_bad_field_types(manager: SettingIntegrityManager) -> None:
    plan = {
        "title": "书",
        "genre": "玄幻",
        "main_character": "甲",
        "core_details": "not-a-list",
        "forbidden_settings": 7,
        "setting_ledger": [],
        "generation_policy": "bad",
    }
    result = manager.validate_task_plan_integrity(plan)
    assert result["valid"] is True
    assert result["core_details_count"] == 0
    assert result["forbidden_count"] == 0


def test_truncate_unserializable_item(manager: SettingIntegrityManager) -> None:
    class _Bad:
        pass

    items: list[Any] = [_Bad(), "短"]
    result = manager._truncate_by_chars(items, max_chars=1000, context="c", field="f")
    assert len(result) == 2
    limited = manager._truncate_by_chars(["很长的设定内容"], max_chars=1, context="c", field="f")
    assert limited == ["很长的设定内容"]


def test_round_robin_empty_and_bad_count(manager: SettingIntegrityManager) -> None:
    assert manager._select_round_robin([], 3, "ctx") == []
    assert manager._select_round_robin(["a", "b"], 0, "ctx") == []
    result = manager._select_round_robin(["a", "b"], 5, "ctx")
    assert len(result) == 5


def test_quick_conflict_check_bad_plan(manager: SettingIntegrityManager) -> None:
    empty = manager.quick_conflict_check(cast(Any, None))
    assert empty["issues"]
    assert empty["has_issues"] is True
    plan = {
        "total_word_count": float("nan"),
        "total_chapters": "bad",
        "words_per_chapter": None,
        "main_character": None,
        "forbidden_settings": None,
        "setting_ledger": None,
    }
    result = manager.quick_conflict_check(plan)
    assert result["issue_count"] >= 2
