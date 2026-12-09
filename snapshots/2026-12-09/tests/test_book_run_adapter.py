"""真实活跃 helper → BookRun 适配器与 S1/S2 文件契约。"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin
from core.book_run import BookRunStore
from core.book_run_adapter import ActiveChainBookAdapter


class FakeQualityInspector:
    def __init__(self, inspection):
        self.inspection = inspection
        self.calls = []

    def inspect_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return dict(self.inspection)


class FakeGenerator:
    def __init__(self, content="第1章 正文\n\n目标完成。"):
        self.content = content
        self.calls = []

    def generate_chapter(self, **kwargs):
        self.calls.append(kwargs)
        path = Path(kwargs["task_plan"]["project_dir"]) / "02_章节" / f"第{kwargs['chapter_num']:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.content, encoding="utf-8")
        return {"success": True, "filepath": str(path)}


class FakeController:
    def __init__(self, inspection=None, content="第1章 正文\n\n目标完成。"):
        self.chapter_generator = FakeGenerator(content)
        self.quality_inspector = FakeQualityInspector(inspection or {
            "score": 80, "passed": True, "issues": [], "l0_violations": [],
        })
        self.progress_tracker = SimpleNamespace(update_progress=lambda **kwargs: None)
        self.logs = []
        self._call_model_with_timeout = None
        self.outline_manager = None

    def _gcb_generate_and_inspect(self, task_id, chapter, plan):
        return AIControllerHelperMixin._gcb_generate_and_inspect(self, task_id, chapter, plan)

    def _gcb_final_quality(self, inspection, generation_res, task_plan=None, chapter=0):
        return AIControllerHelperMixin._gcb_final_quality(
            self, inspection, generation_res, task_plan, chapter,
        )

    def _build_chapter_rewrite_feedback(self, inspection):
        return "针对问题位置修正，不改变无关剧情。"

    def _gcb_fail_result(self, *args, **kwargs):
        raise AssertionError("本测试不预期生成失败")

    def _gcb_refusal_blocked_result(self, *args, **kwargs):
        raise AssertionError("本测试不预期拒答")

    def _read_chapter_content_from_disk(self, generation_res, task_plan, chapter):
        return Path(generation_res["filepath"]).read_text(encoding="utf-8")

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))

    def _gcb_build_outline_context(self, task_id, task_plan):
        return {"chapters": []}

    def _gcb_initial_inspect(self, generation_res, task_plan, chapter, outline):
        content = self._read_content(generation_res, chapter)
        return content, self.quality_inspector.inspect_chapter(
            content=content, chapter_num=chapter, quality_rules={},
            task_plan=task_plan, outline_data=outline,
        )

    def _gcb_rewrite_loop(self, *args, **kwargs):
        return args[1], args[2], args[3]

    def _read_content(self, generation_res, chapter):
        return Path(generation_res["filepath"]).read_text(encoding="utf-8")

    def _gcb_persist_six_piece(self, *args, **kwargs):
        return None

    def _gcb_record_temp_rule(self, *args, **kwargs):
        return None

    def _gcb_resolve_proj_dir(self, task_plan, filepath):
        return task_plan["project_dir"]


def make_adapter(tmp_path, inspection=None, content="第1章 正文\n\n目标完成。"):
    controller = FakeController(inspection, content)
    plan = {
        "task_id": "task-1", "project_dir": str(tmp_path), "total_chapters": 3,
        "genre": "都市", "quality_rules": {},
    }
    store = BookRunStore(tmp_path)
    run = store.create(
        run_id="run-1", task_id="task-1", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=1,
    )
    adapter = ActiveChainBookAdapter(controller, plan, project_dir=tmp_path)

    def fake_model(prompt, options=None):
        if "只做一次聚焦连续性审查" in prompt:
            if "【编辑指令】请在这里续写" in prompt:
                return json.dumps({"l0_violations": ["指令残留"], "facts_usable": False})
            return json.dumps({"l0_violations": [], "facts_usable": True, "score": 70})
        if "S2" in prompt or "次级场景方案" in prompt:
            return json.dumps({
                "goal": "完成本章结果", "beats": ["目标", "阻碍", "选择", "结果"],
                "previous_facts": "上章事实", "next_chapter_start": "正文尚缺",
            }, ensure_ascii=False)
        return "【次级产出·正文】\n第1章\n\n" + "完整场景与因果结果。" * 30

    controller.chapter_generator._call_model_with_timeout = fake_model
    return adapter, controller, store, run


def test_l1_near_band_is_tolerated_not_hard_failed(tmp_path):
    adapter, _, _, run = make_adapter(tmp_path, {
        "score": 65, "passed": False, "issues": ["伏笔超期"], "l0_violations": [],
    })
    outcome = adapter.generate_chapter(run, 1)
    assert outcome["disposition"] == "tolerated"
    assert outcome["quality_passed"] is True
    assert outcome["success"] is True


def test_gateway_does_not_retry_l1_near_band(tmp_path):
    from core.chapter_quality_gateway import ChapterQualityGateway

    adapter, controller, _, run = make_adapter(tmp_path, {
        "score": 65, "passed": False, "issues": ["伏笔超期"], "l0_violations": [],
    })
    outcome = ChapterQualityGateway(controller, adapter.task_plan, chapter=1).generate_and_inspect()
    assert outcome["decision"].disposition.value == "tolerated"
    assert len(controller.chapter_generator.calls) == 1


def test_gateway_retries_high_score_l0_instead_of_trusting_passed(tmp_path):
    from core.chapter_quality_gateway import ChapterQualityGateway

    adapter, controller, _, run = make_adapter(tmp_path, {
        "score": 99, "passed": True, "issues": [], "l0_violations": ["时间线矛盾"],
    })
    outcome = ChapterQualityGateway(controller, adapter.task_plan, chapter=1).generate_and_inspect()
    assert len(controller.chapter_generator.calls) >= 2
    assert outcome["decision"].disposition.value == "blocked"


def test_active_helper_l1_near_band_is_not_hard_failed(tmp_path):
    adapter, controller, _, run = make_adapter(tmp_path, {
        "score": 65, "passed": False, "issues": ["伏笔超期"], "l0_violations": [],
        "l1_signals": ["foreshadow_overdue"],
    })
    controller._gcb_rewrite_loop = AIControllerHelperMixin._gcb_rewrite_loop.__get__(controller)
    result = controller._gcb_generate_and_inspect("task-1", 1, adapter.task_plan)
    assert len(controller.chapter_generator.calls) == 1
    assert result["result"]["quality_passed"] is True
    assert result["result"]["quality_status"] == "tolerated"


def test_active_helper_high_score_l0_retries_and_final_not_passed(tmp_path):
    adapter, controller, _, run = make_adapter(tmp_path, {
        "score": 99, "passed": True, "issues": [], "l0_violations": ["时间线矛盾"],
    })
    controller._gcb_rewrite_loop = AIControllerHelperMixin._gcb_rewrite_loop.__get__(controller)
    result = controller._gcb_generate_and_inspect("task-1", 1, adapter.task_plan)
    assert len(controller.chapter_generator.calls) >= 2
    assert result["result"]["quality_passed"] is False
    assert result["result"]["quality_status"] == "failed"


def test_l0_high_score_is_blocked_and_candidate_not_accepted(tmp_path):
    adapter, _, _, run = make_adapter(tmp_path, {
        "score": 99, "passed": True, "issues": [],
        "l0_violations": ["同场无标记跳视角"],
    })
    outcome = adapter.generate_chapter(run, 1)
    assert outcome["disposition"] == "blocked"
    assert outcome["accepted"] is False
    assert outcome["s1_eligible"] is True
    assert outcome["error_type"] == "l0_unresolved"


def test_book_run_cas_failure_is_not_formal_accepted(tmp_path, monkeypatch):
    adapter, _, _, run = make_adapter(tmp_path)
    monkeypatch.setattr(
        "core.chapter_generation_commit.commit_generated_chapter",
        lambda *args, **kwargs: {
            "accepted": False, "error_type": "effect_conflict",
            "state_error": "event rebound",
        },
    )
    outcome = adapter.generate_chapter(run, 1)
    assert outcome["accepted"] is False
    assert outcome["quality_passed"] is False
    assert outcome["error_type"] == "effect_conflict"
    assert outcome["s1_eligible"] is False
    assert outcome["s2_eligible"] is True


def test_book_run_accepted_projection_degraded_stays_formal(tmp_path, monkeypatch):
    adapter, _, _, run = make_adapter(tmp_path)
    monkeypatch.setattr(
        "core.chapter_generation_commit.commit_generated_chapter",
        lambda *args, **kwargs: {
            "accepted": True, "content_hash": "hash", "state_version": 4,
            "projection_status": "degraded", "recover_required": True,
        },
    )
    outcome = adapter.generate_chapter(run, 1)
    assert outcome["accepted"] is True
    assert outcome["quality_passed"] is True
    assert outcome["projection_status"] == "degraded"
    assert outcome["recover_required"] is True


def test_s1_writes_isolated_files_and_never_formal_projection(tmp_path):
    adapter, _, _, run = make_adapter(tmp_path)
    failure = {"error_type": "l0_unresolved", "issues": ["连续性"], "s1_eligible": True}
    s1 = adapter.produce_secondary_prose(run, 1, failure)
    chapter_dir = tmp_path / "02_章节" / "第001章"
    assert s1["outcome"] == "secondary_prose"
    assert s1["quality_status"] == "review_required"
    assert (chapter_dir / "次级产出_正文.md").exists()
    assert (chapter_dir / "次级产出_质检.json").exists()
    assert not (chapter_dir / "正文.md").exists()
    assert not (tmp_path / "04_正文" / "第001章.md").exists()
    assert "【次级产出·正文】" in (chapter_dir / "次级产出_正文.md").read_text(encoding="utf-8")


def test_s1_l0_or_instruction_residue_is_invalid_and_not_usable(tmp_path):
    adapter, controller, _, run = make_adapter(tmp_path)

    def invalid_s1_model(prompt, options=None):
        if "只做一次聚焦连续性审查" in prompt:
            return json.dumps({"l0_violations": [], "facts_usable": True})
        return "【编辑指令】请在这里续写\n" + "完整正文。" * 40

    controller.chapter_generator._call_model_with_timeout = invalid_s1_model
    failure = {"error_type": "l0_unresolved", "s1_eligible": True}
    s1 = adapter.produce_secondary_prose(run, 1, failure)
    assert s1["outcome"] == "failed"
    assert s1["valid"] is False
    assert s1["usable_as_context"] is False


def test_s2_writes_outline_only_and_not_counted_as_prose(tmp_path):
    adapter, _, _, run = make_adapter(tmp_path)
    failure = {"error_type": "refusal_blocked", "s2_eligible": True}
    s2 = adapter.produce_secondary_outline(run, 2, failure)
    assert s2["outcome"] == "secondary_outline"
    assert s2["prose_status"] == "missing"
    assert Path(s2["outline_path"]).exists()
    assert Path(s2["chapter_json_path"]).exists()
    chapter_dir = tmp_path / "02_章节" / "第002章"
    assert not (chapter_dir / "正文.md").exists()
    assert not (tmp_path / "04_正文" / "第002章.md").exists()
    payload = json.loads(Path(s2["chapter_json_path"]).read_text(encoding="utf-8"))
    assert payload["prose_status"] == "missing"
    assert payload["source_status"] == "secondary_outline"


def test_dependency_strong_when_previous_chapter_missing(tmp_path):
    adapter, _, store, run = make_adapter(tmp_path)
    run["chapters"]["1"] = {"state": "secondary_outline", "accepted": False}
    assert adapter.can_continue_independently(run, 1, {}, 2) is False


def test_finalize_is_failure_safe_and_returns_audit_export_results(tmp_path):
    adapter, _, store, run = make_adapter(tmp_path)
    report = store and {
        "run_id": "run-1", "counts": {"formal": 1}, "chapters": {},
        "target": {"start": 1, "end": 3}, "status": "blocked",
    }
    result = adapter.finalize(run, report)
    assert "audit" in result
    assert "export" in result
    assert result["report"]["success"] is True
    assert Path(result["report"]["json_path"]).exists()
    assert Path(result["export"]["manifest_path"]).exists()


def test_bookrun_restored_quality_report_is_stale_for_new_accepted_hash(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    adapter, _, _, _ = make_adapter(tmp_path)
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    report_path = Path(layout.chapter_quality_json_path(1))
    report_path.write_text(json.dumps({
        "scores": {
            "score": 91, "overall_score": 91,
            "source_hash": "old-accepted-hash", "report_status": "current",
        },
    }), encoding="utf-8")
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="新正文", task_id="task-1")
    state = store.load(1)
    state.accepted_hash = "new-accepted-hash"
    store._save_next_version(state)

    restored = adapter._load_quality_report(1)

    assert restored["overall_score"] == 91
    assert restored["report_status"] == "stale"
    assert restored["current_source_hash"] == "new-accepted-hash"


def test_bookrun_restored_quality_report_current_for_same_hash(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    adapter, _, _, _ = make_adapter(tmp_path)
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    report_path = Path(layout.chapter_quality_json_path(1))
    report_path.write_text(json.dumps({
        "scores": {
            "score": 88, "overall_score": 88,
            "source_hash": "same-hash", "report_status": "current",
        },
    }), encoding="utf-8")
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="正文", task_id="task-1")
    state = store.load(1)
    state.accepted_hash = "same-hash"
    store._save_next_version(state)

    restored = adapter._load_quality_report(1)

    assert restored["report_status"] == "current"
    assert "current_source_hash" not in restored
