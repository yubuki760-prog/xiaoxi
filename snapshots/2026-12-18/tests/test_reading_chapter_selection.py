"""自然阅读必须打开所选产物，且不能把章纲/失败稿当当前正文修订。"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path

import pytest

from core.gui_prose_reading_dialog import read_selected_chapter, selected_chapter_row


class _Tree:
    def __init__(self, rows, selected):
        self.rows = rows
        self.selected = selected

    def selection(self):
        return [self.selected]

    def item(self, item, _option=None):
        return self.rows[item]


def _tree(path: str, chapter: str = "1"):
    return _Tree({"row-1": (chapter, "label", "passed", path)}, "row-1")


def test_duplicate_chapter_rows_match_selected_path(tmp_path):
    formal = tmp_path / "formal.md"
    failed = tmp_path / "failed.md"
    formal.write_text("正式正文", encoding="utf-8")
    failed.write_text("失败候选", encoding="utf-8")
    rows = [
        {"chapter": 1, "state": "passed", "path": str(formal)},
        {"chapter": 1, "state": "failed", "path": str(failed)},
    ]
    tree = _Tree({
        "formal": ("1", "正式", "", str(formal)),
        "failed": ("1", "失败", "", str(failed)),
    }, "failed")

    selected = selected_chapter_row(tree, rows)

    assert selected is rows[1]
    assert selected["path"] == str(failed)


@pytest.mark.parametrize("state", ["secondary_outline", "failed", "missing", "secondary_prose"])
def test_non_authoritative_products_are_not_opened_for_revision(tmp_path, state):
    path = tmp_path / f"{state}.md"
    path.write_text("不是当前 accepted 正文", encoding="utf-8")
    rows = [{"chapter": 1, "state": state, "path": str(path)}]

    row, text, error = read_selected_chapter(_tree(str(path)), rows)

    assert row is None
    assert text == ""
    assert "打开文件" in error


def test_formal_and_legacy_rows_remain_readable(tmp_path):
    path = tmp_path / "chapter.md"
    path.write_text("旧稿正文", encoding="utf-8")
    for state in ("passed", "locally_modified", "legacy_unverified", ""):
        rows = [{"chapter": 1, "state": state, "path": str(path)}]
        row, text, error = read_selected_chapter(_tree(str(path)), rows)
        assert row is rows[0]
        assert text == "旧稿正文"
        assert error == ""


def test_missing_path_and_bad_chapter_do_not_crash(tmp_path):
    rows = [{"chapter": 1, "state": "passed", "path": str(tmp_path / "none.md")}]
    row, text, error = read_selected_chapter(_tree(str(tmp_path / "none.md")), rows)
    assert row is None
    assert text == ""
    assert "没有可读取" in error

    bad_tree = _Tree({"row": ("不是数字", "", "", "")}, "row")
    assert selected_chapter_row(bad_tree, [{"chapter": 1, "path": "x"}]) is None


def test_real_treeview_selected_row_is_distinguished(tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    try:
        from tkinter import ttk

        tree = ttk.Treeview(root, columns=("chapter", "state", "quality", "path"))
        formal = tmp_path / "formal.md"
        failed = tmp_path / "failed.md"
        formal.write_text("正式正文", encoding="utf-8")
        failed.write_text("失败候选", encoding="utf-8")
        rows = [
            {"chapter": 1, "state": "passed", "path": str(formal)},
            {"chapter": 1, "state": "failed", "path": str(failed)},
        ]
        first = tree.insert("", tk.END, values=("1", "正式", "", str(formal)))
        second = tree.insert("", tk.END, values=("1", "失败", "", str(failed)))
        tree.selection_set(second)

        selected = selected_chapter_row(tree, rows)
        assert selected is rows[1]
        assert first != second
    finally:
        root.destroy()


def test_invalid_utf8_chapter_returns_read_error_not_crash(tmp_path):
    path = tmp_path / "gbk.md"
    path.write_bytes("旧稿正文".encode("gbk"))
    rows = [{"chapter": 1, "state": "passed", "path": str(path)}]

    row, text, error = read_selected_chapter(_tree(str(path)), rows)

    assert row is None
    assert text == ""
    assert "正文编码不是 UTF-8" in error


def test_read_error_returns_message(tmp_path, monkeypatch):
    path = tmp_path / "locked.md"
    path.write_text("正文", encoding="utf-8")
    rows = [{"chapter": 1, "state": "passed", "path": str(path)}]

    def fail_read(*_args, **_kwargs):
        message = "sharing violation"
        raise OSError(message)

    monkeypatch.setattr(Path, "read_text", fail_read)
    row, text, error = read_selected_chapter(_tree(str(path)), rows)
    assert row is None
    assert text == ""
    assert "正文读取失败" in error
