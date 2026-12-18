"""设定集查询必须读取真实总账，而不是被旧 catalog 门槛和空实现截断。"""

from __future__ import annotations

import json
from typing import cast

from core.setting_catalog_query import SettingCatalogQuery


def _card(name, category="角色", summary=None, chapter=1, keywords=None):
    return {
        "name": name,
        "category": category,
        "summary": summary or f"{name}的真实设定摘要",
        "content": summary or f"{name}的真实设定摘要",
        "chapter_appeared": chapter,
        "retrieval": {"keywords": keywords or [name]},
        "tags": keywords or [],
    }


def _write_ledger(project_dir, cards, legacy=False):
    directory = project_dir / ("03_设定" if legacy else "system")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "setting_ledger.json"
    path.write_text(json.dumps({"setting_cards": cards}, ensure_ascii=False), encoding="utf-8")
    return path


def test_modern_ledger_exists_without_legacy_catalog(tmp_path):
    _write_ledger(tmp_path, [_card("林远")])
    query = SettingCatalogQuery(str(tmp_path))

    assert query.catalog_exists() is True


def test_query_for_chapter_reads_system_ledger_and_formats_prompt(tmp_path):
    _write_ledger(tmp_path, [_card("林远"), _card("玄剑宗", "势力")])
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_relevant_settings(chapter_num=2, chapter_keywords=["林远"])
    all_candidates = query.query_for_chapter(chapter_num=2)
    prompt = query.format_for_prompt(chapter_num=2)

    assert result["total_count"] == 1
    assert {item["name"] for item in result["settings"]} == {"林远"}
    assert all_candidates["total_count"] == 2
    assert {item["name"] for item in all_candidates["settings"]} == {"林远", "玄剑宗"}
    assert "林远" in prompt
    assert "真实设定摘要" in prompt


def test_empty_modern_ledger_is_still_available_for_future_updates(tmp_path):
    _write_ledger(tmp_path, [])
    query = SettingCatalogQuery(str(tmp_path))

    assert query.catalog_exists() is True
    assert query.query_for_chapter(1)["total_count"] == 0


def test_system_ledger_wins_over_legacy_when_both_exist(tmp_path):
    _write_ledger(tmp_path, [_card("新权威")])
    _write_ledger(tmp_path, [_card("旧数据")], legacy=True)
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_settings()

    assert result["total"] == 1
    assert result["settings"][0]["name"] == "新权威"


def test_legacy_ledger_is_readable_for_old_project(tmp_path):
    _write_ledger(tmp_path, [_card("旧角色")], legacy=True)
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_for_chapter(chapter_num=1)

    assert result["total_count"] == 1
    assert result["settings"][0]["name"] == "旧角色"


def test_keyword_filter_and_empty_project(tmp_path):
    _write_ledger(tmp_path, [_card("林远", keywords=["林远", "主角"]), _card("玄剑宗", keywords=["宗门"])])
    query = SettingCatalogQuery(str(tmp_path))

    filtered = query.search_settings("林远")
    empty_query = SettingCatalogQuery(str(tmp_path / "empty"))

    assert filtered["total"] == 1
    assert filtered["settings"][0]["name"] == "林远"
    assert empty_query.catalog_exists() is False
    assert empty_query.format_for_prompt(1) == ""


def test_multiple_keywords_use_or_and_rank_more_matches_first(tmp_path):
    _write_ledger(tmp_path, [
        _card("林远", keywords=["林远"]),
        _card("玄剑宗", "势力", keywords=["玄剑宗"]),
        _card("林远的剑", "物品", keywords=["林远", "玄剑宗"]),
    ])
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_relevant_settings(2, chapter_keywords=["林远", "玄剑宗"])

    assert result["total_count"] == 3
    assert result["settings"][0]["name"] == "林远的剑"


def test_outline_sentence_finds_named_entity_without_exact_full_sentence(tmp_path):
    _write_ledger(tmp_path, [_card("林远"), _card("玄剑宗", "势力")])
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_relevant_settings(
        2, chapter_outline={"summary": "林远在修复室发现铜钥匙"},
    )

    assert {item["name"] for item in result["settings"]} == {"林远"}


def test_bad_chapter_values_do_not_break_chapter_ranking(tmp_path):
    path = _write_ledger(tmp_path, [_card("林远"), _card("玄剑宗", "势力")])
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["setting_cards"][0]["chapter_appeared"] = "unknown"
    payload["setting_cards"][1]["timeline"] = None
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_for_chapter(chapter_num=2)

    assert result["total_count"] == 2


def test_max_settings_caps_both_items_and_prompt_summary(tmp_path):
    _write_ledger(tmp_path, [_card(f"角色{i}") for i in range(4)])
    query = SettingCatalogQuery(str(tmp_path))

    result = query.query_relevant_settings(1, max_settings=2)

    assert len(result["settings"]) == 2
    assert result["catalog_summary"].count("- [") == 2


def test_non_string_keyword_is_ignored_not_crashing(tmp_path):
    _write_ledger(tmp_path, [_card("林远")])
    query = SettingCatalogQuery(str(tmp_path))

    keywords = cast(list[str], [None, 123, "林远"])
    result = query.query_relevant_settings(1, chapter_keywords=keywords)

    assert result["total_count"] == 1


def test_chapter_facts_update_modern_ledger_and_become_queryable(tmp_path):
    ledger_path = _write_ledger(tmp_path, [])
    query = SettingCatalogQuery(str(tmp_path))
    facts = {"entities": [{"name": "沈青舟", "role": "主角", "description": "持剑远行"}]}

    result = query.update_after_generation(chapter_num=3, extracted_facts=facts)

    assert result["added"] == 1
    assert (tmp_path / "03_设定").exists() is False
    saved = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert any(card["name"] == "沈青舟" for card in saved["setting_cards"])
    found = query.search_settings("沈青舟")
    assert found["total"] == 1
    assert found["results"][0]["name"] == "沈青舟"
