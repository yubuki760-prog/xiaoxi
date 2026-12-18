from __future__ import annotations

from core.outline_capacity_mixin import OutlineCapacityMixin


class _CapacityHarness(OutlineCapacityMixin):
    def __init__(self, outline):
        self.outline = outline
        self.writes = []
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def get_outline(self, task_id, check_only=False):
        return self.outline

    def invalidate_outline_cache(self, task_id=None):
        return None

    def _machine_outline_path(self, task_id):
        return "unused.json"

    def _atomic_write_json(self, file_path: str, data: object) -> None:
        self.writes.append(data)


def test_malformed_existing_chapter_returns_error_without_write():
    harness = _CapacityHarness({"chapters": ["not-a-dict"]})

    result = harness.ensure_chapter_capacity("task", 2)

    assert result["success"] is False
    assert "章节结构" in result["error"]
    assert harness.writes == []


def test_chapters_must_be_a_list():
    harness = _CapacityHarness({"chapters": {"1": {"title": "第一章"}}})

    result = harness.ensure_chapter_capacity("task", 2)

    assert result["success"] is False
    assert "列表" in result["error"]


def test_empty_supplement_items_are_not_counted_or_appended():
    harness = _CapacityHarness({"chapters": [{"title": "已有章节"}]})
    chapters = list(harness.outline["chapters"])

    added = harness._append_supplement_chapters(
        [{}, {"chapter_num": 2}, {"title": "真正的新章", "summary": ""}],
        chapters,
        required=3,
    )

    assert added == 1
    assert len(chapters) == 2
    assert chapters[1]["title"] == "真正的新章"


def test_all_empty_llm_supplements_fail_without_outline_write(monkeypatch):
    harness = _CapacityHarness({"chapters": [{"title": "已有章节"}]})
    monkeypatch.setattr(
        "core.llm_utils.llm_call",
        lambda **kwargs: {"success": True, "content": [{}, {"chapter_num": 2}]},
    )

    result = harness.ensure_chapter_capacity("task", 2)

    assert result["success"] is False
    assert result["added"] == 0
    assert harness.writes == []


def test_supplement_with_summary_only_is_valid():
    harness = _CapacityHarness({"chapters": []})
    chapters = []

    added = harness._append_supplement_chapters(
        [{"summary": "主角调查铜钥匙"}], chapters, required=1,
    )

    assert added == 1
    assert chapters[0]["summary"] == "主角调查铜钥匙"
