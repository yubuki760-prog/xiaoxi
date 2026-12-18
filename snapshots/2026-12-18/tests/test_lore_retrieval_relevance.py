from __future__ import annotations

import json
from typing import Any, cast

from core.lore_retriever import LoreRetriever


def _retriever(tmp_path) -> LoreRetriever:
    settings = tmp_path / "settings"
    settings.mkdir()
    (settings / "characters.json").write_text(
        json.dumps({
            "characters": [
                {
                    "name": "林默",
                    "profile": "林默是旧物修复师，在修复室发现铜钥匙；铜钥匙与养父失踪有关。",
                }
            ]
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    (settings / "unrelated.json").write_text(
        json.dumps({"world": "这是一个与当前章节无关的魔法世界观设定，包含精灵与巨龙。"}, ensure_ascii=False),
        encoding="utf-8",
    )
    return LoreRetriever(str(tmp_path), log_callback=lambda *args, **kwargs: None)


def test_chinese_outline_without_spaces_recalls_character_lore(tmp_path):
    retriever = _retriever(tmp_path)
    outline = "第三章里林默在旧物修复室发现一枚铜钥匙，随后去码头调查失踪的养父"

    result = retriever.retrieve_relevant_lore(outline)

    assert "林默" in result
    assert "铜钥匙" in result
    assert "精灵" not in result


def test_short_character_query_recalls_named_profile(tmp_path):
    retriever = _retriever(tmp_path)

    result = retriever.retrieve_relevant_lore("林默")

    assert "旧物修复师" in result


def test_top_k_limits_output_and_json_file_is_not_duplicated(tmp_path):
    retriever = _retriever(tmp_path)

    result = retriever.retrieve_relevant_lore("林默在修复室调查铜钥匙", top_k=1)

    assert result.count("--- 设定") == 1
    assert result.count("旧物修复师") == 1


def test_invalid_top_k_falls_back_to_five(tmp_path):
    retriever = _retriever(tmp_path)

    result = retriever.retrieve_relevant_lore("林默", top_k=cast(Any, "bad"))

    assert "旧物修复师" in result


def test_short_name_and_role_fields_are_searchable(tmp_path):
    settings = tmp_path / "settings"
    settings.mkdir()
    (settings / "short.json").write_text(
        json.dumps({"characters": [{"name": "沈知微", "role": "刑部仵作"}]}, ensure_ascii=False),
        encoding="utf-8",
    )

    result = LoreRetriever(str(tmp_path)).retrieve_relevant_lore("沈知微")

    assert "刑部仵作" in result


def test_long_outline_can_match_later_key_entity(tmp_path):
    retriever = _retriever(tmp_path)
    prefix = "第三章先描写京城的街景与往来人群，随后主角查阅卷宗并处理若干无关支线。" * 8
    outline = prefix + "结尾林默在修复室发现铜钥匙并想起养父。"

    result = retriever.retrieve_relevant_lore(outline)

    assert "旧物修复师" in result


def test_unrelated_generic_world_setting_is_not_injected(tmp_path):
    retriever = _retriever(tmp_path)

    result = retriever.retrieve_relevant_lore("林默在修复室调查铜钥匙")

    assert "精灵与巨龙" not in result
