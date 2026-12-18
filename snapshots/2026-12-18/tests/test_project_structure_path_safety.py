"""P307: structure adapter category/file/chapter helpers must stay inside project."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.project_structure_adapter import ProjectStructureAdapter


@pytest.fixture
def adapter(tmp_path: Path) -> ProjectStructureAdapter:
    return ProjectStructureAdapter(str(tmp_path / "project"))


def test_setting_category_rejects_traversal(adapter: ProjectStructureAdapter) -> None:
    with pytest.raises(ValueError):
        adapter.get_setting_category_path("../../outside")
    with pytest.raises(ValueError):
        adapter.get_setting_category_path("")


def test_system_filename_rejects_traversal(adapter: ProjectStructureAdapter) -> None:
    with pytest.raises(ValueError):
        adapter.get_system_file_path("../../secret.json")
    with pytest.raises(ValueError):
        adapter.get_system_file_path("a/b.json")


def test_chapter_numbers_normalize_bad_values(adapter: ProjectStructureAdapter) -> None:
    path = adapter.get_chapter_dir("bad")  # type: ignore[arg-type]
    assert path.endswith("第000章")
    assert Path(path).is_dir()
