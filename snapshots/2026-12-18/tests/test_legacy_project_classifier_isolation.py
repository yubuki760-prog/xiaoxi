"""Project classification caches must not leak across project roots."""

from __future__ import annotations

import pytest

from core.project_file_classifier import ProjectFileClassifier, get_project_file_classifier


@pytest.fixture(autouse=True)
def reset_classifiers():
    ProjectFileClassifier.reset_instance()
    yield
    ProjectFileClassifier.reset_instance()


def test_explicit_roots_get_independent_instances(tmp_path):
    root_a = tmp_path / "project_a"
    root_b = tmp_path / "project_b"
    root_a.mkdir()
    root_b.mkdir()

    classifier_a = get_project_file_classifier(root_a)
    classifier_b = get_project_file_classifier(root_b)

    assert classifier_a is not classifier_b
    assert classifier_a.project_root == root_a
    assert classifier_b.project_root == root_b
    assert get_project_file_classifier(root_a) is classifier_a


def test_switching_root_does_not_reuse_previous_stats(tmp_path):
    root_a = tmp_path / "a"
    root_b = tmp_path / "b"
    root_a.mkdir()
    root_b.mkdir()
    first = get_project_file_classifier(root_a)
    first._stats.total_files = 1234

    second = get_project_file_classifier(root_b)

    assert second._stats.total_files == 0
    assert second.get_classification("core/example.py") is None


def test_no_arg_constructor_keeps_legacy_default_singleton():
    first = ProjectFileClassifier()
    second = ProjectFileClassifier()

    assert first is second
    assert first.project_root.name == "筱溪AI"
