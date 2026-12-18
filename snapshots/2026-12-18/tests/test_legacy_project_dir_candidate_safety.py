"""Project IDs are directory names, not arbitrary paths or glob patterns."""

from __future__ import annotations

from core.project_layout import candidate_project_dirs


def test_parent_traversal_id_cannot_select_directory_outside_root(tmp_path, monkeypatch) -> None:
    root = tmp_path / "novel_projects"
    root.mkdir()
    outside = tmp_path / "outside_project"
    outside.mkdir()
    monkeypatch.setattr("core.project_layout.novel_projects_root", lambda: str(root))

    assert candidate_project_dirs("../outside_project") == []
    assert candidate_project_dirs(str(outside)) == []


def test_glob_metacharacter_id_does_not_expand(tmp_path, monkeypatch) -> None:
    root = tmp_path / "novel_projects"
    root.mkdir()
    wildcard_match = root / "作品_abc"
    wildcard_match.mkdir()
    monkeypatch.setattr("core.project_layout.novel_projects_root", lambda: str(root))

    assert candidate_project_dirs("[abc]") == []
    assert candidate_project_dirs("*") == []


def test_normal_suffix_match_still_supported(tmp_path, monkeypatch) -> None:
    root = tmp_path / "novel_projects"
    root.mkdir()
    project = root / "玄幻_作品_abc123"
    project.mkdir()
    monkeypatch.setattr("core.project_layout.novel_projects_root", lambda: str(root))

    assert candidate_project_dirs("abc123") == [str(project.resolve())]
