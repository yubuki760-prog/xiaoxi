"""上下文状态桥：摘要投影与权威结尾读取的等价契约。"""

from core import context_state_bridge


class _Store:
    def __init__(self, project_dir):
        self.project_dir = project_dir

    def summary_context(self, chapter, summary):
        return dict(summary, projection_status="current", summary_usable_as_current=True)


def test_enrich_summaries_marks_unreadable_state_without_forgetting_original():
    def factory(_project):
        class Broken:
            def summary_context(self, chapter, summary):
                raise OSError("unreadable")
        return Broken()

    logs = []
    rows = context_state_bridge.enrich_summaries(
        [{"chapter": 1, "summary": "原摘要"}, "非结构化"], "p1",
        locate_project_dir=lambda _task: "/tmp/project",
        store_factory=factory,
        log=lambda msg, level="INFO": logs.append((msg, level)),
    )
    assert rows[0]["summary"] == "原摘要"
    assert rows[0]["projection_status"] == "state_unavailable"
    assert rows[0]["summary_usable_as_current"] is False
    assert rows[0]["projection_error_type"] == "OSError"
    assert rows[1] == "非结构化"
    assert logs and logs[0][1] == "WARN"


def test_enrich_summaries_uses_existing_store_and_skips_without_project():
    rows = context_state_bridge.enrich_summaries(
        [{"chapter": 2, "summary": "摘要"}], "p1",
        locate_project_dir=lambda _task: "/tmp/project",
        store_factory=_Store, log=lambda *a, **k: None,
    )
    assert rows[0]["projection_status"] == "current"
    assert rows[0]["summary_usable_as_current"] is False
    assert rows[0]["projection_error_type"] == "source_hash_missing"
    assert context_state_bridge.enrich_summaries(
        [{"chapter": 2}], "p1", locate_project_dir=lambda _task: "",
        store_factory=_Store, log=lambda *a, **k: None,
    ) == [{"chapter": 2}]


class _HashStore:
    def __init__(self, row):
        self.row = row

    def summary_context(self, chapter, summary):
        return dict(summary, **self.row)


def test_summary_current_requires_matching_nonempty_source_and_accepted_hash():
    base = {
        "projection_status": "current", "summary_usable_as_current": True,
        "source_hash": "abc", "accepted_hash": "abc",
    }
    rows = context_state_bridge.enrich_summaries(
        [{"chapter": 2, "summary": "可用摘要"}], "p1",
        locate_project_dir=lambda _task: "/tmp/project",
        store_factory=lambda _project: _HashStore(base), log=lambda *a, **k: None,
    )
    assert rows[0]["summary_usable_as_current"] is True

    stale = {**base, "source_hash": "old"}
    rows = context_state_bridge.enrich_summaries(
        [{"chapter": 2, "summary": "旧摘要"}], "p1",
        locate_project_dir=lambda _task: "/tmp/project",
        store_factory=lambda _project: _HashStore(stale), log=lambda *a, **k: None,
    )
    assert rows[0]["projection_status"] == "stale"
    assert rows[0]["summary_usable_as_current"] is False
    assert rows[0]["projection_error_type"] == "source_hash_mismatch"


def test_midterm_digest_warns_when_any_source_summary_is_stale():
    from core.chapter_generator import ChapterGenerator

    generator = ChapterGenerator()
    context = {
        "midterm_digest": "第1章：旧中期事实",
        "previous_summaries": [
            {"chapter": 1, "summary": "旧摘要", "projection_status": "current",
             "summary_usable_as_current": True},
            {"chapter": 2, "summary": "更新摘要", "projection_status": "pending",
             "summary_usable_as_current": False},
        ],
        "archived_summaries": [],
    }
    memory = ChapterGenerator._collect_memory_state(generator, context, 4)
    assert "旧中期事实" in memory["midterm_digest"]
    assert "包含未按当前 accepted 正文重建的旧证据" in memory["midterm_digest"]

    context["previous_summaries"][1].update(
        projection_status="current", summary_usable_as_current=True,
    )
    clean = ChapterGenerator._collect_memory_state(generator, context, 4)
    assert "旧证据" not in clean["midterm_digest"]


def test_archived_digest_uses_formal_chapter_state_range(tmp_path, monkeypatch):
    from core.projection_context_status import archived_range_has_stale_projection

    calls = []

    class Store:
        def __init__(self, project):
            assert str(project) == str(tmp_path)

        def load(self, chapter):
            calls.append(chapter)
            facts_status = "pending" if chapter == 3 else "current"
            return type("State", (), {
                "accepted_hash": "a" * 64,
                "derived_invalidations": [
                    {"target": "summary", "status": "current", "source_hash": "a" * 64},
                    {"target": "facts", "status": facts_status, "source_hash": "a" * 64},
                ],
            })()

    monkeypatch.setattr("core.chapter_state_store.ChapterStateStore", Store)
    stale = archived_range_has_stale_projection(
        str(tmp_path), {"chapters": "1-10", "formal_chapters": [1, 2, 3]},
    )
    assert stale is True and calls == [1, 2, 3]


def test_authoritative_ending_distinguishes_unchecked_missing_and_rejected(monkeypatch):
    class State:
        accepted_hash = "a"
        source_status = "candidate"

    class Checked:
        checked = True
        state = State()

    class Store:
        def __init__(self, _project):
            pass

        def load_checked(self, _chapter):
            return Checked()

        def authoritative_content(self, _chapter):
            return "已接受正文"

    monkeypatch.setattr(context_state_bridge, "_store", lambda project: Store(project))
    assert context_state_bridge.authoritative_ending_content(1, "/tmp/p") == "已接受正文"
    assert context_state_bridge.authoritative_ending_content(1, "") is None

    Checked.checked = False
    assert context_state_bridge.authoritative_ending_content(1, "/tmp/p") == ""
    Checked.checked = True
    Checked.state = None
    assert context_state_bridge.authoritative_ending_content(1, "/tmp/p") is None
