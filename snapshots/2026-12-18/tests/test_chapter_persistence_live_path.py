"""D12 回归：六件套落盘必须挂在权威生成路径（helpers mixin），而非被覆盖的旧内联实现。

实测（2026-12-02 小链路 run3）：实际执行 `AIControllerHelperMixin._generate_chapters_batch`
→ `_gcb_generate_and_inspect`，但六件套接线只在 ai_controller 旧内联
`_generate_chapters_batch`（L12180+）里 → 产物只有 `02_章节/第00N章/正文.md`，
`05_笔记/`、前情叙述、批注笔记、质检报告全缺（D3/D4 复现根因）。
"""
import os
from types import SimpleNamespace

from core import ai_controller_helpers as h


class _StubSubscriber:
    calls: list[dict] = []

    def __init__(self, project_dir):
        self.project_dir = project_dir

    def on_chapter_generated(self, **kwargs):
        _StubSubscriber.calls.append(kwargs)
        return True


def _fake_self(tmp_path):
    fake = SimpleNamespace(
        chapter_generator=SimpleNamespace(
            generate_chapter=lambda **kw: {
                "success": True,
                "filepath": str(tmp_path / "正文.md"),
                "quality_score": 80,
                "quality_passed": True,
            }
        ),
        quality_inspector=SimpleNamespace(
            inspect_chapter=lambda **kw: {"passed": True, "score": 80.0, "issues": ["设定覆盖率偏低 (0%)"]}
        ),
        error_handler=SimpleNamespace(record_error=lambda **kw: "err"),
        progress_tracker=SimpleNamespace(update_progress=lambda **kw: None),
        _read_chapter_content_from_disk=lambda *a, **k: "第1章正文",
        _build_chapter_rewrite_feedback=lambda inspection: "",
        _log=lambda *a, **k: None,
    )
    # 绑定 mixin 真实方法（被测方法已拆分为 _gcb_initial_inspect / _gcb_rewrite_loop 等，
    # 内部会通过 self 调用这些方法；SimpleNamespace 假体需逐个绑定）
    for _name in (
        "_gcb_build_outline_context",
        "_gcb_initial_inspect",
        "_gcb_rewrite_loop",
        "_gcb_final_quality",
        "_gcb_resolve_proj_dir",
        "_gcb_record_temp_rule",
        "_gcb_persist_six_piece",
        "_gcb_quality_for_artifact",
        "_gcb_sixpiece_no_persist",
        "_gcb_fail_result",
    ):
        _method = getattr(h.AIControllerHelperMixin, _name, None)
        if _method is not None:
            setattr(fake, _name, _method.__get__(fake))
    return fake


def test_gcb_writes_six_piece_artifacts(tmp_path, monkeypatch):
    import core.chapter_persistence_subscriber as cps

    _StubSubscriber.calls.clear()
    monkeypatch.setattr(cps, "ChapterPersistenceSubscriber", _StubSubscriber)
    monkeypatch.setattr(cps, "_subscribers", {})
    monkeypatch.setattr(h, "opening_rewrite_budget", lambda *a, **k: 0)

    project_dir = tmp_path / "proj"
    project_dir.mkdir()
    task_plan = {"task_id": "t1", "project_dir": str(project_dir), "genre": "都市悬疑", "total_chapters": 1}

    h.AIControllerHelperMixin._gcb_generate_and_inspect(
        _fake_self(tmp_path), "t1", 1, task_plan, explicit_rewrite=True,
    )

    assert len(_StubSubscriber.calls) == 1, "权威生成路径必须触发六件套落盘"
    call = _StubSubscriber.calls[0]
    assert call["chapter_num"] == 1
    assert call["content"] == "第1章正文"
    # T2 钩子与六件套同路径生效；新写统一落权威 03_设定。
    assert (project_dir / "03_设定" / "临时铁律.json").is_file()


def test_final_score_prefers_inspector_overall_score(tmp_path, monkeypatch):
    """D5-b 实证根因：质检结果只有 overall_score（无 score 键），
    final_score 曾回退到生成器自评 quality_score（67），导致宏观分与质检分口径不一。"""
    import core.chapter_persistence_subscriber as cps

    _StubSubscriber.calls.clear()
    monkeypatch.setattr(cps, "ChapterPersistenceSubscriber", _StubSubscriber)
    monkeypatch.setattr(cps, "_subscribers", {})
    monkeypatch.setattr(h, "opening_rewrite_budget", lambda *a, **k: 0)

    project_dir = tmp_path / "proj2"
    project_dir.mkdir()
    task_plan = {"task_id": "t2", "project_dir": str(project_dir), "genre": "都市悬疑", "total_chapters": 1}

    fake = _fake_self(tmp_path)
    fake.quality_inspector = SimpleNamespace(
        inspect_chapter=lambda **kw: {"passed": True, "overall_score": 80.875, "issues": []}
    )
    res = h.AIControllerHelperMixin._gcb_generate_and_inspect(
        fake, "t2", 1, task_plan, explicit_rewrite=True,
    )

    assert res["result"]["final_score"] == 80.875, "宏观分必须取质检 overall_score，而非生成器自评"


def test_six_piece_quality_uses_real_inspection(tmp_path, monkeypatch):
    """D14 实证：run4 落盘质检报告/评分记录仍用生成器自评（69/通过），
    与真实质检（82.857/未通过）不一致——六件套 quality 必须传真实质检结果。"""
    import core.chapter_persistence_subscriber as cps

    _StubSubscriber.calls.clear()
    monkeypatch.setattr(cps, "ChapterPersistenceSubscriber", _StubSubscriber)
    monkeypatch.setattr(cps, "_subscribers", {})
    monkeypatch.setattr(h, "opening_rewrite_budget", lambda *a, **k: 0)

    project_dir = tmp_path / "proj3"
    project_dir.mkdir()
    task_plan = {"task_id": "t3", "project_dir": str(project_dir), "genre": "都市悬疑", "total_chapters": 1}

    fake = _fake_self(tmp_path)
    fake.quality_inspector = SimpleNamespace(
        inspect_chapter=lambda **kw: {
            "passed": False,
            "overall_score": 82.857,
            "issues": ["主角姓名与核心设定冲突"],
            "suggestions": ["统一主角姓名"],
            "scores": {"plot": 80},
        }
    )
    h.AIControllerHelperMixin._gcb_generate_and_inspect(
        fake, "t3", 1, task_plan, explicit_rewrite=True,
    )

    quality = _StubSubscriber.calls[0]["quality"]
    assert quality["overall_score"] == 82.857
    assert quality["passed"] is False
    assert quality["issues"] == ["主角姓名与核心设定冲突"]


def test_inspect_receives_outline_data(tmp_path, monkeypatch):
    """D16 实证：helpers 调用 inspect_chapter 未传 outline_data →
    8 个大纲依赖检查全部判「数据缺失/不合格」。必须传入权威大纲 + task_plan 设定上下文。"""
    import core.chapter_persistence_subscriber as cps

    monkeypatch.setattr(cps, "ChapterPersistenceSubscriber", _StubSubscriber)
    monkeypatch.setattr(cps, "_subscribers", {})
    monkeypatch.setattr(h, "opening_rewrite_budget", lambda *a, **k: 0)

    project_dir = tmp_path / "proj4"
    project_dir.mkdir()
    task_plan = {
        "task_id": "t4", "project_dir": str(project_dir), "genre": "都市悬疑",
        "total_chapters": 1, "world_setting": {"era": "现代都市"},
    }
    captured: dict = {}
    fake = _fake_self(tmp_path)

    def _inspect(**kwargs):
        captured.update(kwargs)
        return {"passed": True, "overall_score": 80, "issues": []}

    fake.quality_inspector = SimpleNamespace(inspect_chapter=_inspect)
    fake.outline_manager = SimpleNamespace(get_outline=lambda task_id: {"chapters": [{"chapter_num": 1}]})

    h.AIControllerHelperMixin._gcb_generate_and_inspect(
        fake, "t4", 1, task_plan, explicit_rewrite=True,
    )

    outline_data = captured.get("outline_data") or {}
    assert outline_data.get("chapters"), "质检必须收到大纲章节数据"
    assert outline_data.get("world_setting") == {"era": "现代都市"}, "task_plan 设定上下文需合并进大纲数据"


def _accepted_subscriber(project, content):
    from core.chapter_persistence_service import ChapterPersistenceSubscriber
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(project)
    legacy = store.initialize_legacy(1, "")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="run-milestone",
        fencing_token="fence-milestone", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run-milestone",
        fencing_token="fence-milestone", content=content,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-milestone",
        fencing_token="fence-milestone", content_hash=candidate.candidate_hash,
        quality_status="passed", score=88,
    )
    assert accepted.accepted_hash
    return ChapterPersistenceSubscriber(str(project))


def _milestone_event(content, event_id="milestone-event-1"):
    return {"chapter_num": 1, "content": content, "content_summary": "本章摘要",
            "event_id": event_id, "quality": {"passed": True}}


def test_accepted_persistence_records_outline_and_foreshadow(tmp_path):
    import json

    from core.milestone_tracker import MilestoneTracker

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({"chapters": [{
        "chapter_num": 1, "title": "归来", "summary": "主角立下誓言",
        "turning_point": "旧友背叛",
    }]}), encoding="utf-8")
    content = "他日后终将重新回到这座故城。"
    _accepted_subscriber(tmp_path, content)
    from core.chapter_application_service import ChapterApplicationService

    service = ChapterApplicationService(
        SimpleNamespace(), {"task_id": "milestone", "project_dir": str(tmp_path)},
    )
    decision = SimpleNamespace(passed=True, score=88, quality_status="passed")
    service.persist_six_piece(
        str(tmp_path), content, {"summary": "本章摘要"}, 1, {}, decision,
        use_legacy=False, event_id="milestone-event-1",
    )

    milestones = MilestoneTracker(str(tmp_path)).milestones
    assert any("旧友背叛" in item["event"] for item in milestones)
    assert any("主角立下誓言" in item["event"] for item in milestones)
    assert any(item["type"] == "foreshadowing" and "日后" in item["event"]
               for item in milestones)


def test_milestone_requires_accepted_hash_and_is_idempotent(tmp_path):
    from core.chapter_persistence_service import ChapterPersistenceSubscriber
    from core.milestone_tracker import MilestoneTracker

    content = "他日后终将重新回到这座故城。"
    legacy_sub = ChapterPersistenceSubscriber(str(tmp_path))
    assert legacy_sub.on_chapter_generated(_milestone_event(content)) is True
    assert MilestoneTracker(str(tmp_path)).milestones == []

    sub = _accepted_subscriber(tmp_path, content)
    event = _milestone_event(content)
    assert sub.on_chapter_generated(event) is True
    tracker = MilestoneTracker(str(tmp_path))
    os.remove(tracker.milestones_file)

    assert sub.on_chapter_generated(event) is True
    milestones = MilestoneTracker(str(tmp_path)).milestones
    assert len(milestones) == 1
    assert sum(item["type"] == "foreshadowing" for item in milestones) == 1
    assert sub.on_chapter_generated(event) is True
    assert len(MilestoneTracker(str(tmp_path)).milestones) == 1


def test_broken_milestone_history_blocks_event_success_without_overwrite(tmp_path):
    from core.milestone_tracker import MilestoneTracker

    content = "他日后终将重新回到这座故城。"
    sub = _accepted_subscriber(tmp_path, content)
    tracker = MilestoneTracker(str(tmp_path))
    original = b"{broken milestone history"
    with open(tracker.milestones_file, "wb") as handle:
        handle.write(original)

    assert sub.on_chapter_generated(_milestone_event(content)) is False

    with open(tracker.milestones_file, "rb") as handle:
        assert handle.read() == original
