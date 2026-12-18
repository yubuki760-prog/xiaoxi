"""中途改字数：manifest 新 revision、effect 幂等与已写正文不回改。"""

from pathlib import Path

from core.plan_manifest import PlanManifestStore
from core.plan_revision_service import PlanRevisionService


class _Result:
    def __init__(self, values):
        self._values = values

    def to_dict(self):
        return {
            **self._values,
            "_number_sources": {
                "total_word_count": {"source": "user_explicit", "locked": True},
                "words_per_chapter": {"source": "default", "locked": False},
                "total_chapters": {"source": "derived", "locked": False},
            },
        }


def _resolver(data):
    total = int(data["total_word_count"])
    width = int(data.get("words_per_chapter") or 2500)
    return _Result({
        "total_word_count": total,
        "words_per_chapter": width,
        "total_chapters": (total + width // 2) // width,
    })


def test_stale_expected_revision_conflicts_then_reload_and_retry(tmp_path: Path) -> None:
    import pytest

    from core.plan_manifest import RevisionConflictError

    service = PlanRevisionService(tmp_path)
    service.initialize(task_id="t1", numeric_result=_resolver({
        "total_word_count": 100000, "words_per_chapter": 2500,
    }))
    service.change_total_words(
        task_id="t1", target=200000, numeric_resolver=_resolver, effect_key="other:1",
    )

    with pytest.raises(RevisionConflictError) as caught:
        service.change_total_words(
            task_id="t1", target=300000, numeric_resolver=_resolver,
            effect_key="demand:stale", expected_revision=1,
        )
    assert caught.value.expected == 1
    assert caught.value.actual == 2
    current = service.store.load()
    assert current is not None
    assert current["values"]["total_word_count"] == 200000

    retried = service.change_total_words(
        task_id="t1", target=300000, numeric_resolver=_resolver,
        effect_key="demand:fresh", expected_revision=2,
    )
    assert retried["revision"] == 3
    assert retried["values"]["total_word_count"] == 300000


def test_change_words_creates_new_revision_and_keeps_written_files(tmp_path: Path) -> None:
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.parent.mkdir(parents=True)
    body.write_text("已写正文", encoding="utf-8")
    before = body.read_bytes()

    service = PlanRevisionService(tmp_path)
    initial = _resolver({"total_word_count": 100000, "words_per_chapter": 2500})
    service.initialize(task_id="t1", numeric_result=initial)
    result = service.change_total_words(
        task_id="t1", target=500000, numeric_resolver=_resolver,
        effect_key="demand-1:word-count",
    )

    assert result["revision"] == 2
    assert result["values"]["total_word_count"] == 500000
    assert result["values"]["total_chapters"] == 200
    assert result["outline_replan_required"] is True
    assert result["written_chapters_rewritten"] is False
    assert body.read_bytes() == before


def test_controller_word_count_consume_commits_manifest_and_refreshes_session(tmp_path: Path) -> None:
    from types import SimpleNamespace

    from core.ai_controller import _word_count_target_consume

    class Planner:
        def __init__(self, plan):
            self.plan = plan

        def get_plan(self, task_id):
            data = dict(self.plan)
            manifest = PlanManifestStore(tmp_path).load()
            if manifest is not None:
                data["plan_revision"] = int(manifest["revision"])
                data.update(manifest["values"])
            return data

        def _save_plan(self, plan):
            self.plan = dict(plan)

    plan = {
        "task_id": "t1", "project_dir": str(tmp_path),
        "total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40,
        "_number_sources": {},
    }
    planner = Planner(plan)
    session = SimpleNamespace(reload_plan_revision=lambda manifest: setattr(session, "revision", manifest["revision"]))
    controller = SimpleNamespace(
        current_task_id="t1", task_planner=planner,
        current_project_dir_path=str(tmp_path), _plot_flow_session=session,
        _log=lambda message, *args, **kwargs: messages.append(str(message)),
    )
    messages = []

    _word_count_target_consume(controller, {"word_count": 300000, "demand_id": "d1"})

    manifest = PlanManifestStore(tmp_path).load()
    assert manifest is not None, messages
    # 旧项目无 manifest：先建立 legacy revision=1，再提交变更 revision=2。
    assert manifest["revision"] == 2
    assert manifest["values"]["total_word_count"] == 300000
    assert manifest["values"]["total_chapters"] == 120, (manifest["sources"], messages)
    assert session.revision == manifest["revision"]
    assert planner.get_plan("t1")["plan_revision"] == manifest["revision"]
    assert planner.get_plan("t1")["total_chapters"] == 120


def test_controller_per_chapter_consume_commits_width_not_total(tmp_path: Path) -> None:
    from types import SimpleNamespace

    from core.ai_controller import _word_count_target_consume
    from core.user_demand_models import ParsedDemand

    class Planner:
        def __init__(self, plan):
            self.plan = plan

        def get_plan(self, _task_id):
            data = dict(self.plan)
            manifest = PlanManifestStore(tmp_path).load()
            if manifest is not None:
                data["plan_revision"] = int(manifest["revision"])
                data.update(manifest["values"])
            return data

        def _save_plan(self, plan):
            self.plan = dict(plan)

    plan = {
        "task_id": "t1", "project_dir": str(tmp_path),
        "total_word_count": 500000, "words_per_chapter": 3000, "total_chapters": 167,
        "_number_sources": {"total_word_count": {"source": "user_explicit", "locked": True}},
    }
    planner = Planner(plan)
    controller = SimpleNamespace(
        current_task_id="t1", task_planner=planner,
        current_project_dir_path=str(tmp_path), _plot_flow_session=None,
        _log=lambda message, *args, **kwargs: None,
    )
    demand = ParsedDemand(
        demand_id="per-chapter-cas", raw_prompt="每章2000字", target_word_count=2000,
        field_sources={"words_per_chapter": {"source": "user_explicit", "locked": True}},
    )

    assert _word_count_target_consume(controller, demand) is True
    manifest = PlanManifestStore(tmp_path).load()
    assert manifest is not None
    assert manifest["revision"] == 2
    assert manifest["values"]["total_word_count"] == 500000
    assert manifest["values"]["words_per_chapter"] == 2000
    assert manifest["values"]["total_chapters"] == 250
    effects = manifest["applied_effects"]
    assert effects[-1]["effect_key"] == "per-chapter-cas:change_total_words"
    assert effects[-1]["effect"] == {"type": "change_words_per_chapter", "target": 2000}


def test_explicit_30_chapters_revision_reaches_session_splitter(
    tmp_path: Path, monkeypatch,
) -> None:
    from types import SimpleNamespace

    from core.plan_numeric_policy import resolve_numeric_fields
    from core.plot_flow_session import PlotFlowSession

    service = PlanRevisionService(tmp_path)
    service.initialize(
        task_id="t1",
        numeric_result=resolve_numeric_fields(total_word_count=100000, total_chapters=30),
    )
    result = service.change_total_words(
        task_id="t1",
        target=500000,
        numeric_resolver=lambda data: resolve_numeric_fields(data, revise=True),
        effect_key="demand-1:word-count",
    )
    assert result["values"] == {
        "total_word_count": 500000,
        "words_per_chapter": 16667,
        "total_chapters": 30,
    }

    session = PlotFlowSession.__new__(PlotFlowSession)
    session._task_plan = {
        "project_dir": str(tmp_path),
        "plan_revision": 1,
        "total_word_count": 100000,
        "words_per_chapter": 3333,
        "total_chapters": 30,
    }
    session._plan_revision = 1
    assert session.ensure_current_plan_revision()
    assert session._task_plan["words_per_chapter"] == 16667

    captured = {}

    class _Splitter:
        def __init__(self, words_per_chapter):
            captured["words_per_chapter"] = words_per_chapter

        def calculate_optimal_chapter_count(self, total_words):
            return 1

        def split_into_chapters(self, content, **kwargs):
            return [SimpleNamespace(
                start_pos=0, end_pos=len(content), word_count=len(content),
                end_type="end", has_hook=False,
            )]

    monkeypatch.setattr("core.smart_chapter_splitter.SmartChapterSplitter", _Splitter)
    session._all = "正文。"
    session._beat_bounds = []
    session._start = 1
    session._chapters = []
    session._log = lambda *args, **kwargs: None
    session._split_and_stamp()

    assert captured["words_per_chapter"] == 16667
    assert len(session._chapters) == 1


def test_change_words_replay_same_effect_is_idempotent(tmp_path: Path) -> None:
    service = PlanRevisionService(tmp_path)
    service.initialize(
        task_id="t1",
        numeric_result=_resolver({"total_word_count": 100000, "words_per_chapter": 2500}),
    )
    first = service.change_total_words(
        task_id="t1", target=300000, numeric_resolver=_resolver,
        effect_key="demand-1:word-count",
    )
    replay = service.change_total_words(
        task_id="t1", target=300000, numeric_resolver=_resolver,
        effect_key="demand-1:word-count",
        expected_revision=1,
    )

    assert replay["revision"] == first["revision"] == 2
    assert replay.get("idempotent_replay") is True
    stored = PlanManifestStore(tmp_path).load()
    assert stored is not None
    assert len(stored["applied_effects"]) == 1
