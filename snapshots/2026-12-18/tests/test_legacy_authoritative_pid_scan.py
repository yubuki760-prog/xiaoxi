"""Project-root scanning must not treat polluted project IDs as paths/globs."""

from __future__ import annotations

from core.authoritative_path_engine import resolve_project_dir


def _root(tmp_path, monkeypatch):
    root = tmp_path / "novel_projects"
    root.mkdir()
    monkeypatch.setattr("core.authoritative_path_engine.NOVEL_PROJECTS_DIR", root)
    return root


def test_traversal_pid_cannot_select_outside_directory(tmp_path, monkeypatch) -> None:
    _root(tmp_path, monkeypatch)
    outside = tmp_path / "outside"
    outside.mkdir()

    result = resolve_project_dir(hint_pid="../outside", source="test")

    assert result is None


def test_absolute_pid_is_not_used_as_project_root_candidate(tmp_path, monkeypatch) -> None:
    _root(tmp_path, monkeypatch)
    outside = tmp_path / "outside_abs"
    outside.mkdir()

    result = resolve_project_dir(hint_pid=str(outside), source="test")

    assert result is None


def test_glob_pid_does_not_match_unrelated_project(tmp_path, monkeypatch) -> None:
    root = _root(tmp_path, monkeypatch)
    unrelated = root / "玄幻_作品_abc"
    unrelated.mkdir()

    result = resolve_project_dir(hint_pid="*", source="test")

    assert result is None


def test_visible_suffix_match_still_resolves(tmp_path, monkeypatch) -> None:
    root = _root(tmp_path, monkeypatch)
    project = root / "玄幻_作品_id123"
    project.mkdir()

    result = resolve_project_dir(hint_pid="id123", source="test")

    assert result == str(project.resolve())
