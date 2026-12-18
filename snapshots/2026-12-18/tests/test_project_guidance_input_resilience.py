"""P301: malformed persisted directives and guidance lists must not lose user updates."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.project_guidance_pack import (
    _normalize_str_list,
    record_author_directive,
    save_guidance_pack,
)


def _pack_with_directives(tmp_path: Path, directives: list[Any]) -> None:
    pack = {
        "version": 1,
        "source": "manual",
        "author_directives": directives,
    }
    assert save_guidance_pack(tmp_path, pack) is True


def test_normalize_str_list_skips_none_and_containers() -> None:
    assert _normalize_str_list([None, "", "  ", {"bad": 1}, ["nested"], 0, "ok"]) == ["0", "ok"]


def test_new_directive_bad_revision_falls_back(tmp_path: Path) -> None:
    _pack_with_directives(tmp_path, [])

    entry = record_author_directive(
        tmp_path,
        {"action": "set", "text": "本章放慢", "revision": "bad"},
    )

    assert entry is not None
    assert entry["revision"] == 1


def test_supersede_old_bad_revision_does_not_block_new_directive(tmp_path: Path) -> None:
    old = {
        "id": "ad_old",
        "text": "旧要求",
        "topic": "general",
        "scope_type": "book",
        "chapter_start": None,
        "chapter_end": None,
        "active": True,
        "revision": "not-an-int",
    }
    _pack_with_directives(tmp_path, [old, None, "bad"])

    entry = record_author_directive(
        tmp_path,
        {"action": "set", "text": "新要求", "topic": "general", "scope_type": "book"},
    )

    assert entry is not None
    assert entry["revision"] == 2
