"""Task6：弧生成不得用 qscore 绕过统一质检与 accepted 提交。"""

from __future__ import annotations

from types import MethodType, SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin


class Inspector:
    def inspect_chapter(self, **kwargs):
        return {
            "score": 99, "passed": True, "issues": [],
            "l0_violations": ["l0_continuity_hard_error"],
        }


def test_arc_l0_does_not_save_or_mark_success(tmp_path):
    saved = []
    ctrl = SimpleNamespace(
        chapter_generator=SimpleNamespace(
            _safe_save_chapter=lambda *args: saved.append(args) or {"filepath": "x", "success": True},
        ),
        quality_inspector=Inspector(),
        outline_manager=None,
        _gcb_build_outline_context=lambda *args: None,
        _gcb_resolve_proj_dir=lambda plan, path: str(tmp_path),
        _gcb_record_temp_rule=lambda *args: None,
        _gcb_persist_six_piece=lambda *args: None,
        _gcba_persist_six_piece=lambda *args: None,
        _post_chapter_success=lambda *args: None,
        _log=lambda *args, **kwargs: None,
    )
    generated = []
    AIControllerHelperMixin._gcba_emit_chapter(
        ctrl,  # ty: ignore[invalid-argument-type]
        {"task_id": "t", "project_dir": str(tmp_path)}, "t", 1,
        "弧正文", {"word_count": 4}, 99, generated, 1, 1,
    )
    assert saved == []
    assert generated
    assert generated[0]["success"] is False
    assert generated[0]["quality_passed"] is False
    assert generated[0]["quality_status"] == "failed"


class AcceptedInspector:
    def inspect_chapter(self, **kwargs):
        return {
            "score": 85.2,
            "overall_score": 85.2,
            "passed": True,
            "issues": ["章末钩子偏弱"],
            "suggestions": ["增强危机升级"],
            "scores": {"character_consistency": 95, "pacing": 71},
            "checks": {"genre": {"passed": True, "score": 90}},
            "unverifiable_checks": ["growth"],
        }


class _VerifiedAcceptedInspector(AcceptedInspector):
    """真实已采纳质检：零 unverifiable（含 unverifiable 一律 needs_review，见 test_quality_decision_downgrade_policy）。"""

    def inspect_chapter(self, **kwargs):
        result = dict(super().inspect_chapter(**kwargs))
        result["unverifiable_checks"] = []
        return result


def _accepted_ctrl(tmp_path, persisted):
    return SimpleNamespace(
        chapter_generator=SimpleNamespace(
            _safe_save_chapter=lambda *args: {"filepath": "正文.md", "success": True},
        ),
        quality_inspector=AcceptedInspector(),
        outline_manager=None,
        _gcb_build_outline_context=lambda *args: {"chapters": [{"chapter_num": 1}]},
        _gcb_resolve_proj_dir=lambda plan, path: str(tmp_path),
        _gcb_record_temp_rule=lambda *args: None,
        _gcb_persist_six_piece=lambda *args: None,
        _gcba_persist_six_piece=lambda *args: persisted.append(args),
        _post_chapter_success=lambda *args: {},
        _log=lambda *args, **kwargs: None,
    )


def test_arc_six_piece_preserves_full_quality_artifact(tmp_path):
    persisted = []
    generated = []
    ctrl = _accepted_ctrl(tmp_path, persisted)
    ctrl.quality_inspector = _VerifiedAcceptedInspector()
    ctrl._gcb_quality_for_artifact = MethodType(
        AIControllerHelperMixin._gcb_quality_for_artifact, ctrl,
    )

    AIControllerHelperMixin._gcba_emit_chapter(
        ctrl, {"task_id": "t", "project_dir": str(tmp_path)}, "t", 1,
        "弧正文", {"word_count": 4}, 85.2, generated, 1, 1,
    )

    assert generated[0]["quality_passed"] is True
    quality = persisted[0][-1]
    assert quality["overall_score"] == 85.2
    assert quality["scores"]["character_consistency"] == 95
    assert quality["checks"]["genre"]["score"] == 90
    assert quality["issues"] == ["章末钩子偏弱"]
    assert quality["suggestions"] == ["增强危机升级"]
    # 已采纳产物 unverifiable 必为空：unverifiable 非空一律 needs_review（f43d94 授权保守降级语义）
    assert quality["unverifiable_checks"] == []


def test_arc_rejected_candidate_is_preserved_as_candidate_not_accepted(tmp_path):
    from pathlib import Path
    saved = []
    ctrl = _accepted_ctrl(tmp_path, [])
    ctrl.quality_inspector.inspect_chapter = lambda **kwargs: {"score": 91, "passed": False, "issues": ["钩子弱"]}
    ctrl.chapter_generator._safe_save_chapter = lambda *args: saved.append(args) or {"filepath": "正文.md"}
    generated = []
    AIControllerHelperMixin._gcba_emit_chapter(
        ctrl, {"task_id": "t", "project_dir": str(tmp_path)}, "t", 1,
        "未通过但可修订的弧正文", {"word_count": 9}, 91, generated, 1, 1)
    assert generated[0]["success"] is False and generated[0]["quality_passed"] is False
    candidate = Path(generated[0]["candidate_path"])
    assert candidate.is_file() and candidate.with_suffix(".json").is_file()
    assert candidate.read_text(encoding="utf-8") == "未通过但可修订的弧正文"
    assert not (tmp_path / "02_章节" / "第001章" / "正文.md").exists()
    assert saved == [], "未通过稿不得走正式正文保存"


def test_rejected_candidate_metadata_failure_cleans_orphan(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import core.safe_utils as safe_utils
    from core.chapter_generation_commit import preserve_rejected_candidate
    monkeypatch.setattr(safe_utils, "atomic_write_json", lambda *args, **kwargs: False)
    decision = SimpleNamespace(quality_status="needs_review", score=91)
    assert preserve_rejected_candidate(str(tmp_path), 1, "候选正文", {}, decision) == ""
    assert not list(tmp_path.rglob("failed_*.md")), "元数据失败不得留下孤立候选正文"


def test_arc_quality_markdown_renders_nested_scores_and_unverifiable_items():
    from core.quality_report_rendering import build_quality_report_md

    report = build_quality_report_md(1, "第一章", AcceptedInspector().inspect_chapter())

    assert "**人物一致性**：95" in report
    assert "**节奏把控**：71" in report
    assert "**类型契合**：90" in report
    assert "growth" in report
    assert "未评估 / 部分未评估" in report
