"""Dynamic lore storage must survive old malformed JSON and avoid duplicates."""

from __future__ import annotations

import json

from core.deep_lore_expander import DeepLoreExpander


def _expander(tmp_path):
    return DeepLoreExpander(str(tmp_path), {"genre": "玄幻"}, log_callback=lambda *_a, **_k: None)


def test_malformed_dynamic_collections_are_filtered(tmp_path):
    lore_dir = tmp_path / "03_设定"
    lore_dir.mkdir()
    (lore_dir / "dynamic_knowledge.json").write_text(
        json.dumps({"dynamic_characters": None, "dynamic_hooks": {"bad": 1}}),
        encoding="utf-8",
    )

    expander = _expander(tmp_path)

    assert expander._dynamic_characters == []
    assert expander._dynamic_hooks == []
    assert expander.add_dynamic_character("林川", chapter=3) is True


def test_non_dict_entries_do_not_block_character_update(tmp_path):
    expander = _expander(tmp_path)
    expander._dynamic_characters = [None, "bad", {"name": "林川", "traits": ["谨慎"]}]

    assert expander.add_dynamic_character("林川", description="发现密信", chapter=4) is True

    character = next(c for c in expander._dynamic_characters if isinstance(c, dict) and c.get("name") == "林川")
    assert character["description"] == "发现密信"


def test_same_named_open_hook_is_not_appended_twice(tmp_path):
    expander = _expander(tmp_path)

    assert expander.add_dynamic_hook("断剑之谜", "断剑暗藏秘密", chapter=2) is True
    assert expander.add_dynamic_hook("断剑之谜", "断剑指向旧王朝", chapter=5) is True

    hooks = [h for h in expander._dynamic_hooks if isinstance(h, dict)]
    assert len(hooks) == 1
    assert hooks[0]["name"] == "断剑之谜"
    assert hooks[0]["planted_chapter"] == 2
