"""远古项目路径入口的跨分隔符与目录创建回归。"""

import pytest

from core.project_path_manager import ProjectPathManager, sanitize_path_component


def test_missing_posix_absolute_directory_is_not_treated_as_project_id(tmp_path):
    target = tmp_path / "missing" / "MyBook"
    raw = target.as_posix()

    result = ProjectPathManager.ensure_project_structure(raw)

    assert result == str(target.resolve())
    assert target.is_dir()


def test_missing_windows_absolute_directory_is_created_at_original_root(tmp_path):
    target = tmp_path / "missing-win" / "MyBook"

    result = ProjectPathManager.ensure_project_structure(str(target))

    assert result == str(target.resolve())
    assert target.is_dir()


def test_relative_directory_with_separator_is_resolved_not_prefixed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = ProjectPathManager.ensure_project_structure("novel_projects/MyBook")

    assert result == str((tmp_path / "novel_projects" / "MyBook").resolve())
    assert (tmp_path / "novel_projects" / "MyBook").is_dir()


@pytest.mark.parametrize("raw", ["..", "."])
def test_invalid_project_ids_cannot_escape_project_root(raw):
    with pytest.raises(ValueError, match="项目 ID"):
        ProjectPathManager.ensure_project_structure(raw)


def test_sanitizer_strips_null_and_path_traversal():
    assert sanitize_path_component("../..\\Book\x00") == "Book"


@pytest.mark.parametrize(("raw", "expected"), [
    ("a:b?c* d.txt", "a_b_c_ d.txt"),
    ('"quote"<pipe>|', "_quote__pipe__"),
    ("话题 目录（1）", "话题 目录（1）"),
    ("book. ", "book"),
])
def test_sanitizer_removes_windows_invalid_characters(raw, expected):
    assert sanitize_path_component(raw) == expected
