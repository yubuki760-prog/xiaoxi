import pytest

from core.context_state_bridge import memory_summary_text


@pytest.mark.parametrize("item", [
    {"summary": "缺少章号的旧事实"},
    {"chapter": None, "summary": "空章号"},
    {"chapter": "bad", "summary": "损坏章号"},
    {"chapter": 0, "summary": "零章号"},
    {"chapter": -1, "summary": "负章号"},
])
def test_current_chapter_rejects_unprovable_structured_prior_summary(item):
    assert memory_summary_text(item, "previous_summaries", 5) is None


def test_numeric_chapter_strings_and_strict_prior_boundary_remain_supported():
    assert memory_summary_text(
        {"chapter": "4", "summary": "上一章事实"}, "previous_summaries", 5,
    ) == "上一章事实"
    assert memory_summary_text(
        {"chapter": 5, "summary": "当前章不得提前注入"}, "previous_summaries", 5,
    ) is None
    assert memory_summary_text(
        {"chapter": 6, "summary": "未来章不得注入"}, "previous_summaries", 5,
    ) is None


def test_archived_and_unknown_current_chapter_compatibility_is_preserved():
    item = {"summary": "归档块可能没有逐条目章号"}
    assert memory_summary_text(item, "archived_summaries", 20) == "归档块可能没有逐条目章号"
    assert memory_summary_text(item, "archived_summaries", None) == "归档块可能没有逐条目章号"
    assert memory_summary_text(item, "previous_summaries", None) == "归档块可能没有逐条目章号"


def test_collect_memory_state_skips_bad_chapter_summary_and_facts(monkeypatch):
    from core.chapter_generator import ChapterGenerator

    generator = ChapterGenerator()
    calls = []

    def fail_if_read(_path, expected_accepted_hash=""):
        calls.append((_path, expected_accepted_hash))
        return ["不应出现的旧事实"]

    monkeypatch.setattr(
        "core.projection_fact_rebuild.load_fact_snapshot", fail_if_read,
    )
    context = {
        "previous_summaries": [{
            "chapter": "bad",
            "summary": "损坏章号的摘要",
            "facts_snapshot_path": "/tmp/facts.json",
            "accepted_hash": "old-hash",
        }],
        "archived_summaries": [],
    }

    memory = generator._collect_memory_state(context, 5)

    assert "facts" not in memory
    assert calls == []
