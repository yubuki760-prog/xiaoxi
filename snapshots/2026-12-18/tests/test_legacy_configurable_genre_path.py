"""Genre override persistence must stay inside the configured config directory."""

from __future__ import annotations

import json

import pytest

from core.configurable_parameters import ConfigurableParameters


def _isolated_manager(tmp_path, monkeypatch) -> ConfigurableParameters:
    manager = ConfigurableParameters.__new__(ConfigurableParameters)
    manager._params = {}
    manager._genre_overrides = {}
    monkeypatch.setattr("core.configurable_parameters.GENRE_CONFIG_DIR", tmp_path / "genre_overrides")
    return manager


@pytest.mark.parametrize("genre", ["../../escape", "..\\escape", "", ".", ".."])
def test_invalid_genre_is_rejected_before_memory_or_disk_change(tmp_path, monkeypatch, genre) -> None:
    manager = _isolated_manager(tmp_path, monkeypatch)

    with pytest.raises(ValueError, match="genre"):
        manager.set_genre_override(genre, "chapter_generation", "x", 1)

    assert manager._genre_overrides == {}
    assert not (tmp_path / "escape.json").exists()


def test_valid_genre_is_persisted_and_reloadable(tmp_path, monkeypatch) -> None:
    config_dir = tmp_path / "genre_overrides"
    manager = _isolated_manager(tmp_path, monkeypatch)

    manager.set_genre_override("玄幻", "chapter_generation", "default_words_per_chapter", 3200)

    path = config_dir / "玄幻.json"
    assert path.is_file()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["chapter_generation"]["default_words_per_chapter"] == 3200
    assert not list(config_dir.glob("*.tmp"))
