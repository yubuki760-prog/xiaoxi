"""Character cards must stay project-scoped and survive one bad format."""

from __future__ import annotations

import json

from core.character_repository import CharacterRepository
from core.context_builder import ContextBuilder
from core.context_character_lines_mixin import ContextCharacterLinesMixin


def _write_card(project, name: str, role: str, *, valid_json: bool = True) -> None:
    char_dir = project / "03_设定" / "角色卡"
    char_dir.mkdir(parents=True, exist_ok=True)
    path = char_dir / f"角色卡_{name}.json"
    if valid_json:
        path.write_text(
            json.dumps({"role": role, "appearance": role}, ensure_ascii=False),
            encoding="utf-8",
        )
    else:
        path.write_text('{"role": "broken"', encoding="utf-8")


class _Context(ContextCharacterLinesMixin):
    pass


def test_context_repository_reads_current_project_not_singleton_root(tmp_path):
    current = tmp_path / "current"
    other = tmp_path / "other"
    _write_card(current, "林川", "当前工程主角")
    _write_card(other, "林川", "其他工程主角")
    repo = CharacterRepository(str(other))

    data = _Context()._lfc_fetch_char_data("林川", str(current), repo)

    assert data is not None
    assert data["role"] == "当前工程主角"


def test_context_entry_uses_current_project_card(tmp_path, monkeypatch):
    current = tmp_path / "current"
    other = tmp_path / "other"
    _write_card(current, "林川", "当前工程主角")
    _write_card(other, "林川", "其他工程主角")
    monkeypatch.setattr(
        "core.character_repository.get_character_repository",
        lambda: CharacterRepository(str(other)),
    )
    builder = object.__new__(ContextBuilder)
    builder.association_hub = None
    monkeypatch.setattr(builder, "_lfc_dynamic_relationships", lambda *_args: None)
    monkeypatch.setattr(builder, "_lfc_scene_trace", lambda *_args: None)
    monkeypatch.setattr(builder, "_lfc_voice_guide", lambda *_args: None)

    text = builder._load_and_filter_characters(str(current), ["林川"], "大纲")

    assert "当前工程主角" in text
    assert "其他工程主角" not in text


def test_context_does_not_borrow_other_project_card_when_current_missing(tmp_path):
    current = tmp_path / "current"
    other = tmp_path / "other"
    current.mkdir()
    _write_card(other, "林川", "其他工程主角")
    repo = CharacterRepository(str(other))

    data = _Context()._lfc_fetch_char_data("林川", str(current), repo)

    assert data is None


def test_corrupt_json_falls_back_to_valid_markdown(tmp_path):
    _write_card(tmp_path, "林川", "损坏", valid_json=False)
    md_path = tmp_path / "03_设定" / "角色卡" / "角色卡_林川.md"
    md_path.write_text(
        "### 林川\n\n## 外貌\n眉眼锐利\n\n## 性格特征\n- 谨慎\n- 坚毅\n",
        encoding="utf-8",
    )
    repo = CharacterRepository(str(tmp_path))

    card = repo.get_character_card("林川", str(tmp_path))
    data = _Context()._lfc_fetch_char_data("林川", str(tmp_path), repo)

    assert card is not None
    assert card.source_format == "md"
    assert data is not None
    assert data["appearance"] == "眉眼锐利"
    assert data["personality_traits"] == ["谨慎", "坚毅"]


def test_valid_json_still_takes_priority_over_markdown(tmp_path):
    _write_card(tmp_path, "林川", "JSON角色")
    md_path = tmp_path / "03_设定" / "角色卡" / "角色卡_林川.md"
    md_path.write_text("## 外貌\nMarkdown角色\n", encoding="utf-8")
    repo = CharacterRepository(str(tmp_path))

    card = repo.get_character_card("林川", str(tmp_path))

    assert card is not None
    assert card.source_format == "json"
    assert card.role == "JSON角色"
