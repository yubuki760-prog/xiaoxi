"""Milestone storage must stay list-shaped and chapter rewrites must be idempotent."""

from __future__ import annotations

import json

import pytest

from core.milestone_tracker import MilestoneTracker, load_chapter_outline_for_milestones


@pytest.fixture
def tracker(tmp_path):
    return MilestoneTracker(str(tmp_path), log_callback=lambda *_a, **_k: None)


def test_non_list_index_starts_empty(tmp_path):
    project = tmp_path
    tracker = MilestoneTracker(str(project), log_callback=lambda *_a, **_k: None)
    import os
    os.makedirs(tracker.milestones_dir, exist_ok=True)
    tracker.milestones_file = os.path.join(tracker.milestones_dir, "milestones.json")
    with open(tracker.milestones_file, "w", encoding="utf-8") as handle:
        json.dump({"chapter": 1}, handle)

    loaded = tracker._load_milestones()

    assert loaded == []


@pytest.mark.parametrize("payload", ["{broken json", json.dumps({"chapter": 1})])
def test_corrupt_history_is_not_overwritten_by_new_milestone(tmp_path, payload):
    first = MilestoneTracker(str(tmp_path), log_callback=lambda *_a, **_k: None)
    original = payload.encode("utf-8")
    with open(first.milestones_file, "wb") as handle:
        handle.write(original)
    tracker = MilestoneTracker(str(tmp_path), log_callback=lambda *_a, **_k: None)

    assert tracker.milestones == []
    with pytest.raises(ValueError, match="禁止覆盖"):
        tracker.add_milestone(4, "新转折", "关键")

    with open(first.milestones_file, "rb") as handle:
        assert handle.read() == original


def test_same_chapter_outline_is_not_duplicated_on_rewrite(tracker):
    outline = {"title": "转折", "summary": "主角发现密信", "turning_point": "信任破裂"}

    tracker.record_chapter_milestones(3, "正文没有伏笔词", outline)
    tracker.record_chapter_milestones(3, "正文没有伏笔词", outline)

    assert len(tracker.milestones) == 2
    assert sum(m["type"] == "turning_point" for m in tracker.milestones) == 1
    assert sum(m["type"] == "milestone" for m in tracker.milestones) == 1


def test_same_chapter_foreshadow_sentence_is_idempotent(tracker):
    content = "他终于明白，师父所说的“日后”另有深意，伏笔早已埋下。"

    tracker.record_chapter_milestones(8, content, None)
    first_count = len(tracker.milestones)
    tracker.record_chapter_milestones(8, content, None)

    assert len(tracker.milestones) == first_count
    assert len([m for m in tracker.milestones if m["type"] == "foreshadowing"]) == 1


def test_context_anchors_include_global_and_recent(tracker):
    tracker.add_milestone(1, "早期事件", "重要", scope="global")
    tracker.add_milestone(9, "上一章事件", "关键")

    text = tracker.get_context_anchors(10, max_anchors=10)

    assert "早期事件" in text
    assert "上一章事件" in text


def test_current_chapter_outline_is_not_injected_as_previous_event(tracker):
    tracker.add_milestone(3, "门外调查员已经进入并定性", "旧章纲")

    assert tracker.get_context_anchors(3) == ""


def test_stale_or_reopened_accepted_hash_anchors_are_filtered(tracker, monkeypatch):
    from types import SimpleNamespace

    from core.chapter_state_store import ChapterStateStore

    tracker.add_milestone(2, "失效旧稿事件", "旧", metadata={"source_hash": "stale"})
    tracker.add_milestone(2, "当前接受事件", "新", metadata={"source_hash": "current"})
    state = SimpleNamespace(
        accepted_hash="current", source_status="candidate", recover_required=True,
    )
    monkeypatch.setattr(ChapterStateStore, "load", lambda self, chapter: state)
    assert "当前接受事件" not in tracker.get_context_anchors(3)

    state.source_status = "accepted_ai"
    state.recover_required = False
    text = tracker.get_context_anchors(3)
    assert "当前接受事件" in text
    assert "失效旧稿事件" not in text


@pytest.mark.parametrize(
    "payload",
    [
        {"chapter_num": None, "chapter": 7, "title": "直接章节"},
        {"chapters": [{"chapter_number": 7, "title": "顶层列表"}]},
        {"volumes": [{"chapters": [{"chapter": 7, "title": "卷内章节"}]}]},
    ],
)
def test_outline_lookup_reads_supported_shapes(tmp_path, payload):
    outline_path = tmp_path / "01_大纲" / "machine_outline.json"
    outline_path.parent.mkdir(parents=True, exist_ok=True)
    outline_path.write_text(json.dumps(payload), encoding="utf-8")

    result = load_chapter_outline_for_milestones(str(tmp_path), 7)

    assert result["title"] in {"直接章节", "顶层列表", "卷内章节"}
