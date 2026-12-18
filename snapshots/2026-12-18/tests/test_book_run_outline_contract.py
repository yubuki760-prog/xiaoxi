"""BookRun 必须按仓储真实签名读取当前 task 的指定章纲。"""

from types import SimpleNamespace

import pytest

from core.book_run_adapter import ActiveChainBookAdapter


def _adapter(manager):
    return ActiveChainBookAdapter(
        SimpleNamespace(outline_manager=manager),
        {"task_id": "task-1", "project_dir": "/books/p1"},
        project_dir="/books/p1",
    )


def test_outline_from_manager_passes_task_id_and_chapter_num():
    calls = []

    class Manager:
        def get_chapter_outline(self, task_id, chapter_num):
            calls.append((task_id, chapter_num))
            return {"chapter_num": chapter_num, "summary": "本章真实目标"}

    outline = _adapter(Manager())._chapter_outline(3)

    assert calls == [("task-1", 3)]
    assert outline["summary"] == "本章真实目标"


@pytest.mark.allow_quiet_fallback(reason="专门验证真实章纲读取异常后回退整书条目，且 note_quiet_fallback 已留痕")
def test_outline_getter_failure_falls_back_to_whole_book_chapter_item():
    class Manager:
        def get_chapter_outline(self, task_id, chapter_num):
            raise TypeError("missing chapter_num")

        def get_outline(self, task_id):
            assert task_id == "task-1"
            return {"chapters": [{"chapter_num": 2, "summary": "第三章整书条目"}]}

    outline = _adapter(Manager())._chapter_outline(2)

    assert outline["summary"] == "第三章整书条目"
