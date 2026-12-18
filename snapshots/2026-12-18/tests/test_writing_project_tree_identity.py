"""项目树行身份：相同 project_id 的不同目录不得争抢同一 iid。"""

import tkinter as tk

import pytest

from core.gui_writing_center import WritingCenter
from tests.test_writing_center_widget import Commands


@pytest.fixture
def center():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    widget = WritingCenter(root, commands=Commands())
    yield widget
    root.destroy()


def test_duplicate_project_id_from_two_directories_can_render_and_select(center):
    center._projects = [
        {"project_id": "same", "name": "甲目录", "path": "/books/a"},
        {"project_id": "same", "name": "乙目录", "path": "/books/b"},
    ]

    center._filter_projects()

    rows = center.project_tree.get_children()
    assert len(rows) == 2
    assert rows[0] != rows[1]
    center.project_tree.selection_set(rows[1])
    assert center._selected_project()["path"] == "/books/b"


def test_repeated_refresh_does_not_keep_stale_rows(center):
    project = {"project_id": "p1", "name": "第一本", "path": "/books/p1"}
    center._projects = [project]
    center._filter_projects()
    center._projects = [project, {**project, "path": "/books/p1-副本"}]
    center._filter_projects()
    center._filter_projects()

    assert len(center.project_tree.get_children()) == 2
