"""弧路径必须复用统一重写闭环；拒绝稿不得直接成为终态。"""
from __future__ import annotations

import pytest

from core.ai_controller_event_governance_mixin import AIEventGovernanceMixin
from core.ai_controller_helpers import AIControllerHelperMixin


def _inspection(score: float, issue: str = "") -> dict:
    return {
        "score": score,
        "overall_score": score,
        "passed": score >= 60,
        "coverage": 1.0,
        "score_basis": "evaluated",
        "issues": [issue] if issue else [],
        "suggestions": ["修正主角指代并保留调查动作"] if issue else [],
    }


class _Inspector:
    def __init__(self, scores):
        self.scores = list(scores)
        self.contents: list[str] = []

    def inspect_chapter(self, *, content, **_kwargs):
        self.contents.append(content)
        score = self.scores[min(len(self.contents) - 1, len(self.scores) - 1)]
        issue = "主角沈砚秋代词漂移：姓名附近出现‘他’，原文：他问自己" if score < 60 else ""
        return _inspection(score, issue)


class _Generator:
    def __init__(self, revised: str = "修订后的完整正文"):
        self.revised = revised
        self.calls: list[dict] = []

    def generate_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "content": self.revised, "filepath": ""}


class _ArcHost(AIControllerHelperMixin):
    def __init__(self, inspector, generator):
        self.quality_inspector = inspector
        self.chapter_generator = generator
        self.saved: list[str] = []
        self.logs: list[str] = []
        self.project_id = None
        generator._safe_save_chapter = (
            lambda _task_id, _num, content, _quality, _plan:
            self.saved.append(content) or {"filepath": "chapter.md", "success": True}
        )

    def _log(self, message, level="INFO"):
        self.logs.append(str(message))

    def _gcb_build_outline_context(self, _task_id, _task_plan):
        return {}

    def _gcb_quality_for_artifact(self, inspection, score, passed):
        return {"score": score, "passed": passed, "issues": inspection.get("issues", [])}

    def _gcba_persist_six_piece(self, *_args, **_kwargs):
        return None

    def _post_chapter_success(self, task_plan, chapter_num, gen_res, inspection, *_args):
        return {"chapter": chapter_num, "success": True, "content": gen_res.get("content", "")}


def _plan() -> dict:
    return {
        "task_id": "task-arc-rewrite",
        "project_dir": "",
        "quality_rules": {"min_score_coverage": 0.70},
    }


def _emit(host, generated):
    host._gcba_emit_chapter(
        _plan(), "task-arc-rewrite", 1, "上一版完整正文", {"word_count": 8},
        80, generated, 1, 1,
    )


def test_arc_rejected_draft_is_rewritten_reinspected_and_only_then_committed():
    inspector = _Inspector([40, 85])
    generator = _Generator()
    host = _ArcHost(inspector, generator)
    generated: list[dict] = []

    _emit(host, generated)

    assert len(generator.calls) == 1, "首检失败后必须进入一次真实重写"
    guide = generator.calls[0]["continuation_guide"]
    assert "代词漂移" in guide["rewrite_feedback"]
    assert "上一版正文" in guide["rewrite_feedback"]
    assert "上一版完整正文" in guide["rewrite_feedback"], "重写模型必须看到原稿，而非只收到低分"
    assert inspector.contents == ["上一版完整正文", "修订后的完整正文"]
    assert host.saved == ["修订后的完整正文"]
    assert generated[0]["success"] is True
    assert generated[0]["quality_passed"] is True
    assert generated[0]["final_score"] == 85


def test_arc_rewrite_budget_exhaustion_never_commits_and_preserves_best_candidate(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr("core.ai_controller_helpers.opening_rewrite_budget", lambda *_: 1)
    monkeypatch.setattr(
        "core.chapter_generation_commit.preserve_rejected_candidate",
        lambda _dir, _chapter, content, _inspection, _decision: f"candidate:{content}",
    )
    inspector = _Inspector([40, 45])
    generator = _Generator("略有改善但仍不合格")
    host = _ArcHost(inspector, generator)
    host.chapter_generator._safe_save_chapter = lambda *_args: host.saved.append("bad") or {
        "filepath": "bad.md", "success": True,
    }
    generated: list[dict] = []

    _emit(host, generated)

    assert len(generator.calls) == 1
    assert host.saved == [], "预算耗尽仍不合格的稿件不得进入正式保存"
    assert generated[0]["success"] is False
    assert generated[0]["quality_passed"] is False
    assert generated[0]["candidate_path"] == "candidate:略有改善但仍不合格"
    assert generated[0]["rewrite_attempts"] == 2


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
