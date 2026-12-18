"""Quality-gate boundary regressions extracted from arc rewrite loop tests."""
from __future__ import annotations

from core.ai_controller_event_governance_mixin import AIEventGovernanceMixin
from tests.test_arc_rewrite_loop import _Generator, _inspection, _plan


def test_repetition_rewrite_feedback_excludes_copyable_full_previous_draft():
    from core.chapter_quality_gateway import ChapterQualityGateway

    inspection = _inspection(27, "第2章存在与第1章高度近似的整段")
    inspection["text_audit"] = {"hard_findings": [{
        "type": "cross_chapter_exact_paragraph",
        "issue": "第2章复制了第1章的 ≥80 字段落",
        "evidence": "必须删除的重复段落证据",
        "suggestion": "改写为本章新进展",
    }]}
    gateway = object.__new__(ChapterQualityGateway)
    gateway.chapter = 2
    gateway._inspection_for_rewrite = lambda value: value
    gateway._feedback = lambda value, score: "重复证据：必须删除的重复段落证据"
    from types import SimpleNamespace

    guide = gateway._rewrite_guide(
        inspection, SimpleNamespace(score=27), False, "旧稿全文" * 100,
    )

    assert "旧稿全文" not in guide["rewrite_feedback"]
    assert "不得把上一版全文作为续写模板" in guide["rewrite_feedback"]
    assert "必须删除的重复段落证据" in guide["rewrite_feedback"]


def test_identity_finding_is_not_tolerated_as_l1_even_with_high_score():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = _inspection(85)
    inspection["passed"] = False
    inspection["l1_signals"] = ["emotion_arc"]
    inspection["identity_findings"] = [{
        "requires_review": True,
        "issue": "主角沈砚秋代词漂移",
        "evidence": "沈砚秋……他问自己",
    }]
    decision = evaluate_chapter_quality(
        inspection, {"content": "沈砚秋放下工具。她抬起头。"},
        task_plan={}, chapter=1,
    )
    assert decision.passed is False
    assert any("代词漂移" in item for item in decision.mechanical_issues)


def test_near_duplicate_score_gain_with_same_issue_stops_after_one_rewrite(monkeypatch):
    from core.chapter_quality_gateway import ChapterQualityGateway

    monkeypatch.setattr("core.ai_controller_helpers.opening_rewrite_budget", lambda *_: 5)
    old = "沈砚秋检查义肢。" * 80
    new = old.replace("检查义肢", "仔细检查义肢", 1)
    inspections = [
        {**_inspection(82, "提前揭露：算法熵增税的阈值与扣除机制被完整说明"), "passed": False},
        {**_inspection(88, "提前揭露：算法熵增税的阈值与扣除机制被完整说明"), "passed": False},
    ]

    class _GatewayInspector:
        def __init__(self):
            self.calls = 0

        def inspect_chapter(self, **_kwargs):
            result = dict(inspections[min(self.calls, 1)])
            self.calls += 1
            return result

    class _Controller:
        def __init__(self):
            self.chapter_generator = _Generator(new)
            self.quality_inspector = _GatewayInspector()
            self.logs = []

        def _log(self, message, level="INFO"):
            self.logs.append(message)

    controller = _Controller()
    gateway = ChapterQualityGateway(controller, _plan(), chapter=1, outline_context={})
    generation_res = {"success": True, "content": old}
    result, final_content, inspection, failure = gateway.rewrite_from_inspection(
        generation_res, old, inspections[0],
    )
    assert failure is None
    assert len(controller.chapter_generator.calls) == 1
    assert final_content == new
    assert inspection["rewrite_stopped_reason"] == "near_duplicate_without_pass"
    assert gateway.attempts[-1]["content_similarity"] >= 0.93
    assert gateway.attempts[-1]["improved"] is False


def test_quality_generation_draft_does_not_copy_to_formal_projection(tmp_path, monkeypatch):
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    class _SaveHost(ChapterGenerationPipelineMixin):
        project_id = "p1"

        def __init__(self):
            self.saved = []
            self.logs = []

        def _log(self, message, level="INFO"):
            self.logs.append(str(message))

        def _save_chapter_content_atomic(self, **kwargs):
            self.saved.append(kwargs)
            runtime = tmp_path / "runtime" / "draft.txt"
            runtime.parent.mkdir(parents=True, exist_ok=True)
            runtime.write_text(kwargs["content"], encoding="utf-8")
            return {"filepath": str(runtime), "success": True}

    import core.chapter_generation_pipeline_mixin as pipeline

    monkeypatch.setattr(pipeline, "candidate_project_dirs", lambda *_args: [tmp_path])
    host = _SaveHost()
    plan = {"project_dir": str(tmp_path), "_quality_candidate_draft": True}
    result = host._ghc_save_and_copy(
        "task-1", 1, "修订草稿正文", plan, {}, {"passed": False}, False,
    )
    formal = tmp_path / "02_章节" / "第001章" / "正文.md"
    assert not formal.exists(), "终审前草稿不得同步为正式正文"
    assert result["save_result"].get("formal_projection_deferred") is True
    assert result["save_result"]["filepath"].endswith("draft.txt")


def test_quality_event_without_score_says_unevaluated_instead_of_none_or_zero():
    class _EventHost(AIEventGovernanceMixin):
        learning_engine = None

        def __init__(self):
            self.messages: list[str] = []

        def _log(self, message, level="INFO"):
            self.messages.append(str(message))

    host = _EventHost()
    host._on_quality_inspected_event(chapter_num=1, score=None)
    assert "未形成有效综合分" in host.messages[0]
    assert "None" not in host.messages[0]

    host._on_quality_inspected_event(chapter_num=1, score=0)
    assert "得分: 0" in host.messages[1]

    host._on_quality_inspected_event(
        chapter_num=1, score=0, score_basis="partial", coverage=0.38,
        unverified=[{"check": f"d{i}"} for i in range(7)],
    )
    assert "部分覆盖" in host.messages[2]
    assert "7 项未评估" in host.messages[2]
    assert "扣分后" in host.messages[2]
