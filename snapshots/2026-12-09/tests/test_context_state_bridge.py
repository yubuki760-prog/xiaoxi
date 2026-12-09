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
    assert context_state_bridge.enrich_summaries(
        [{"chapter": 2}], "p1", locate_project_dir=lambda _task: "",
        store_factory=_Store, log=lambda *a, **k: None,
    ) == [{"chapter": 2}]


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


def test_project_dir_is_injected_before_context_builder_runs(tmp_path):
    from core.chapter_generator import ChapterGenerator
    from core.context_builder import ContextBuilder

    generator = object.__new__(ChapterGenerator)
    project_dir = str(tmp_path)
    generator.task_plan = {"project_dir": project_dir, "main_character": "沈薇"}
    generator.context_builder = object.__new__(ContextBuilder)
    generator.context_builder.task_plan = {}
    generator.context_builder.project_dir = ""
    generator.context_builder._log = lambda *args, **kwargs: None
    generator._log = lambda *args, **kwargs: None
    observed = []

    def build_context(_task_id, _chapter, _seed):
        observed.append((
            generator.context_builder.task_plan.get("project_dir"),
            generator.context_builder.project_dir,
            generator.context_builder._cbc_locate_project_dir(_task_id),
        ))
        return {"world_setting": "已有世界设定"}

    generator._build_context_with_cards = build_context
    generator._safe_build_context("task-1", 1, {}, {}, {})

    assert observed == [(project_dir, project_dir, project_dir)]


def test_project_dir_injection_without_task_plan_is_non_fatal():
    from types import SimpleNamespace

    from core.chapter_generator import ChapterGenerator

    generator = object.__new__(ChapterGenerator)
    generator.context_builder = SimpleNamespace(task_plan={"project_dir": "stale"})

    generator._sbc_inject_project_dir()

    assert generator.context_builder.task_plan == {}
