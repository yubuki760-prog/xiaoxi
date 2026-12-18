"""Card prompt assembly must respect its character budget exactly."""

from __future__ import annotations

from core.setting_card_processor import SettingCardProcessor, _truncate


def _processor(tmp_path, monkeypatch):
    processor = SettingCardProcessor(str(tmp_path), log_callback=lambda *_a, **_k: None)
    monkeypatch.setattr(
        processor,
        "generate_card_prompt_section",
        lambda card, strategy, chapter_num, outline: f"【{card['name']}】" + card["summary"] * 40,
    )
    return processor


def _card(name: str) -> dict[str, object]:
    return {
        "id": name,
        "name": name,
        "entity_type": "worldview",
        "importance": 1.0,
        "summary": f"{name}的关键设定。",
    }


def test_truncated_section_stops_and_result_respects_budget(tmp_path, monkeypatch):
    processor = _processor(tmp_path, monkeypatch)
    cards = [_card("甲"), _card("乙")]

    text = processor.get_chapter_card_context(
        1, cards, {}, chapter_outline={}, max_chars=180,
    )

    assert len(text) <= 180
    assert "甲" in text


def test_truncation_ellipsis_cannot_exceed_budget(tmp_path, monkeypatch):
    processor = SettingCardProcessor(str(tmp_path), log_callback=lambda *_a, **_k: None)
    monkeypatch.setattr(
        processor,
        "generate_card_prompt_section",
        lambda card, strategy, chapter_num, outline: "连" * 500,
    )

    text = processor.get_chapter_card_context(1, [_card("甲")], {}, max_chars=100)

    assert len(text) <= 100


def test_truncate_tiny_budgets_never_exceed_limit():
    for limit in range(6):
        text = _truncate("没有标点的长文本", limit)
        assert len(text) <= limit


def test_non_positive_budget_returns_empty(tmp_path, monkeypatch):
    processor = _processor(tmp_path, monkeypatch)

    assert processor.get_chapter_card_context(1, [_card("甲")], {}, max_chars=0) == ""
    assert processor.get_chapter_card_context(1, [_card("甲")], {}, max_chars=-1) == ""
