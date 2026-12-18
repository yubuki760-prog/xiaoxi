"""Protagonist identity-card retrieval and legacy ledger regressions."""
from __future__ import annotations

import json


def _ensure_protagonist_cards(tmp_path, monkeypatch, cards, main_character="林默"):
    from core.setting_card_manager import SettingCardManager

    monkeypatch.setattr(SettingCardManager, "_floor_level2_extract", lambda *a, **k: None)
    monkeypatch.setattr(SettingCardManager, "_floor_creative_generate", lambda *a, **k: None)
    monkeypatch.setattr(SettingCardManager, "_floor_level3_skeleton", lambda *a, **k: None)
    monkeypatch.setattr(SettingCardManager, "_enrich_cards_content", lambda *a, **k: None)
    monkeypatch.setattr(SettingCardManager, "_run_strategy_analysis", lambda *a, **k: None)
    monkeypatch.setattr(SettingCardManager, "_emit_event", lambda *a, **k: None)
    manager = SettingCardManager(log_callback=lambda *a, **k: None)
    spec = {
        "title": "雨夜档案", "genre": "都市悬疑", "main_character": main_character,
        "total_word_count": 1000, "words_per_chapter": 2000,
        "user_original_prompt": "短提示", "setting_cards": cards,
    }
    result = manager.ensure_cards(tmp_path / "project", spec)
    ledger_path = tmp_path / "project" / "system" / "setting_ledger.json"
    on_disk = json.loads(ledger_path.read_text(encoding="utf-8"))
    return result, on_disk


def test_ensure_cards_binds_named_protagonist_to_career_card_for_retrieval(tmp_path, monkeypatch):
    career_card = {
        "name": "档案修复师", "entity_type": "character",
        "summary": "主角，在修复浸水卷宗时发现自己的失踪记录。",
    }
    result, on_disk = _ensure_protagonist_cards(tmp_path, monkeypatch, [career_card])

    assert result["success"] is True
    card = next(c for c in on_disk["setting_cards"] if c["name"] == "档案修复师")
    assert "林默" in card["retrieval"]["aliases"]
    assert "林默" in card["retrieval"]["keywords"]
    assert "林默" in card["retrieval"]["search_text"]
    assert any("林默" in rule for rule in card["consistency_rules"])
    assert card["id"] == "character_档案修复师"


def test_ensure_cards_does_not_merge_main_name_when_named_card_exists(tmp_path, monkeypatch):
    cards = [
        {"name": "林默", "entity_type": "character", "summary": "本书主角，档案修复师。"},
        {"name": "档案修复师", "entity_type": "character", "summary": "主角的职业身份说明。"},
    ]
    _result, on_disk = _ensure_protagonist_cards(tmp_path, monkeypatch, cards)

    career = next(c for c in on_disk["setting_cards"] if c["name"] == "档案修复师")
    assert "林默" not in career["retrieval"]["aliases"]


def test_ensure_cards_does_not_bind_main_name_to_unrelated_supporting_card(tmp_path, monkeypatch):
    supporting = {
        "name": "周启明", "entity_type": "character",
        "summary": "当年的经办人，回避旧案调查。",
    }
    _result, on_disk = _ensure_protagonist_cards(tmp_path, monkeypatch, [supporting])

    card = next(c for c in on_disk["setting_cards"] if c["name"] == "周启明")
    assert "林默" not in card["retrieval"]["aliases"]
    assert "林默" not in card["retrieval"]["search_text"]


def test_retrieve_cards_repairs_legacy_ledger_alias_in_memory(tmp_path, monkeypatch):
    from core.setting_card_manager import SettingCardManager

    _result, on_disk = _ensure_protagonist_cards(tmp_path, monkeypatch, [{
        "name": "档案修复师", "entity_type": "character",
        "summary": "主角，在修复浸水卷宗时发现自己的失踪记录。",
    }])
    project_dir = tmp_path / "project"
    ledger_path = project_dir / "system" / "setting_ledger.json"
    for card in on_disk["setting_cards"]:
        if card["name"] == "档案修复师":
            card["retrieval"]["aliases"] = []
            card["retrieval"]["keywords"] = ["档案修复师"]
            card["retrieval"]["search_text"] = "档案修复师"
    ledger_path.write_text(json.dumps(on_disk, ensure_ascii=False), encoding="utf-8")
    before_read = ledger_path.read_bytes()

    manager = SettingCardManager(log_callback=lambda *a, **k: None)
    monkeypatch.setattr(manager, "_emit_event", lambda *a, **k: None)
    retrieved = manager.retrieve_cards(project_dir, query="林默", limit=12)

    card = next(c for c in retrieved["cards"] if c["name"] == "档案修复师")
    assert "林默" in card["retrieval"]["aliases"]
    assert "林默" in card["retrieval"]["search_text"]
    assert ledger_path.read_bytes() == before_read
