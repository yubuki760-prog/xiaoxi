"""Malformed persisted directive metadata must not break prompt assembly."""

from __future__ import annotations

from typing import Any, cast

from core.prose_author_directives import (
    directive_applies,
    render_active_directives,
    select_active_directives,
)


def _directive(**overrides):
    item = {
        "id": "ad_1",
        "text": "保持简洁",
        "topic": "general",
        "scope_type": "book",
        "active": True,
        "revision": 1,
    }
    item.update(overrides)
    return item


def test_non_numeric_revision_does_not_abort_selection():
    directives = [
        _directive(id="ad_old", revision="bad"),
        _directive(id="ad_new", revision=2),
    ]

    selected = select_active_directives(directives, 3)

    assert [item["id"] for item in selected] == ["ad_new"]


def test_string_chapter_and_invalid_range_are_handled():
    item = _directive(scope_type="chapter_range", chapter_start="2", chapter_end="4")

    assert directive_applies(item, cast(Any, "3")) is True
    assert directive_applies(item, cast(Any, "bad")) is False
    invalid = _directive(scope_type="chapter_range", chapter_start="bad")
    assert directive_applies(invalid, 3) is False


def test_non_mapping_entries_are_skipped_in_render():
    directives = cast(Any, [None, "bad", _directive()])
    text = render_active_directives(directives, 1)

    assert "保持简洁" in text


def test_reversed_chapter_range_never_applies():
    item = _directive(scope_type="chapter_range", chapter_start=5, chapter_end=2)

    assert directive_applies(item, 3) is False
