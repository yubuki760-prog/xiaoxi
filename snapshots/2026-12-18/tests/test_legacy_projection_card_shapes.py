"""Malformed chapter-card manager results must not be marked current."""

from __future__ import annotations

import json
from pathlib import Path

from core.projection_rebuilders import _chapter_card_failure, _chapter_card_matches

TEXT = "林远走进房间，记住了三张工牌。"


def test_non_mapping_manager_result_is_failed_receipt() -> None:
    assert "unexpected_result" in _chapter_card_failure("ok")


def test_corrupt_card_word_count_does_not_match_content(tmp_path: Path) -> None:
    card_dir = tmp_path / "system" / "chapter_cards" / "chapter_0001"
    card_dir.mkdir(parents=True)
    (card_dir / "card.json").write_text(
        json.dumps({"chapter_num": 1, "word_count": "many"}), encoding="utf-8",
    )

    assert _chapter_card_matches(tmp_path, 1, TEXT) is False
