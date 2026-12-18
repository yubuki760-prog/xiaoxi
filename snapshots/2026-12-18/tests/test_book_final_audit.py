"""Task 14：30/47 章共用终审覆盖、异常 checked=False、LLM 预算与只报告。"""

import json
from pathlib import Path

from core.book_final_audit import (
    CHECK_NAMES,
    audit_report_freshness,
    run_full_audit,
    save_audit_reports,
)


def test_identity_projection_detects_conflict_without_silent_name_choice():
    from core.task_planner import reconcile_identity_projection

    plan = {
        "main_character": "林越",
        "writing_constraints": {"protagonist_name": "沈知微"},
        "spec": {"main_character": "主角"},
    }
    report = reconcile_identity_projection(plan)
    assert report["status"] == "conflict"
    assert report["field"] == "protagonist_name"
    assert set(report["values"]) == {"林越", "沈知微"}
    assert plan["main_character"] == "林越"
    assert plan["writing_constraints"]["protagonist_name"] == "沈知微"
    assert plan["identity_conflict"] is True


def test_identity_projection_fills_placeholder_from_confirmed_name():
    from core.task_planner import reconcile_identity_projection

    plan = {
        "main_character": "林越",
        "writing_constraints": {"protagonist_name": "主角"},
    }
    report = reconcile_identity_projection(plan)
    assert report["status"] == "aligned"
    assert plan["writing_constraints"]["protagonist_name"] == "林越"
    assert plan.get("identity_conflict") is not True


def test_s1_status_wrapper_is_not_opening_paragraph() -> None:
    from core.book_final_audit import _first_body_paragraph

    content = "【次级产出·正文】\n# 第001章\n\n训练馆的空调开得很足。\n\n第二段。"
    assert _first_body_paragraph(content) == "训练馆的空调开得很足。"


def test_opening_audit_s1_real_text_does_not_report_empty() -> None:
    from core.book_final_audit import _run_chapter_endings_audit

    chapters = [{
        "number": 1,
        "content": "【次级产出·正文】\n# 第001章\n\n训练馆的空调开得很足，但林越的后背还是汗湿了一片。\n\n第三轮换气。",
        "source_status": "secondary_prose",
    }]
    result = _run_chapter_endings_audit(chapters)
    openings = [item for item in result["findings"] if item.get("position") == "章首"]
    assert all("首段为空" not in item["issue"] for item in openings)


def test_resolution_ending_is_not_forced_into_hook_requirement() -> None:
    from core.book_final_audit import _run_chapter_endings_audit

    content = (
        "听证会结束，公司承认旧版风险并承担责任。\n\n"
        "林越拿回资格和奖金，把研究署名写进报告。主要谜团已经揭开，"
        "队友与受害者各自开始新生活，本卷故事完整结束。"
    )
    result = _run_chapter_endings_audit([{"number": 20, "content": content}])
    assert result["ending_hook_types"][20] == "resolution"
    assert not any(item.get("chapter") == 20 and item.get("position") == "章尾" for item in result["findings"])


def test_all_five_checks_have_executed_or_skipped_for_30_and_47() -> None:
    for chapters in (30, 47):
        result = run_full_audit(
            handlers={"timeline": lambda: {"checked": True, "findings": []}},
            executed={"timeline"},
            reasons={name: "not_configured" for name in CHECK_NAMES if name != "timeline"},
        )
        assert len(result.checks) == 5
        assert result.checks["timeline"]["status"] == "executed"
        assert all(result.checks[name]["status"] == "skipped" for name in CHECK_NAMES[1:])
        assert result.status == "partial"
        assert result.as_dict()["auto_rewrite"] is False


def test_check_exception_is_checked_false_not_full_pass() -> None:
    def broken():
        raise RuntimeError("timeline unavailable")

    result = run_full_audit(
        handlers={"timeline": broken}, executed=set(CHECK_NAMES),
        reasons={name: "ok" for name in CHECK_NAMES[1:]},
    )
    assert result.checked is False
    assert result.checks["timeline"]["status"] == "failed"
    assert "timeline unavailable" in result.checks["timeline"]["error"]


def test_deterministic_mode_has_zero_llm_calls_and_budget_is_enforced() -> None:
    result = run_full_audit(executed=set())
    assert result.llm_calls == 0
    assert result.status == "partial"

    over = run_full_audit(
        handlers={"timeline": lambda: {"checked": True, "llm_calls": 3}},
        executed={"timeline"}, max_llm_calls=1,
    )
    assert over.status == "partial"
    assert over.checks["llm_budget"]["checked"] is False


def test_reports_saved_and_findings_do_not_modify_chapters(tmp_path: Path) -> None:
    chapter = tmp_path / "正文.md"
    chapter.write_text("原正文", encoding="utf-8")
    result = run_full_audit(
        handlers={
            "timeline": lambda: {
                "checked": True,
                "findings": [{"chapter": 3, "severity": "warning", "issue": "时间线冲突", "suggestion": "人工确认"}],
            },
        },
        executed={"timeline"},
    )
    paths = save_audit_reports(tmp_path, result)
    assert Path(paths["json"]).exists() and Path(paths["md"]).exists()
    assert Path(paths["review_queue"]).exists()
    queue = json.loads(Path(paths["review_queue"]).read_text(encoding="utf-8"))
    assert queue["items"][0]["message"] == "时间线冲突"
    assert any(row["check"] == "timeline" for row in queue["coverage"])
    assert "时间线冲突" in Path(paths["md"]).read_text(encoding="utf-8")
    assert chapter.read_text(encoding="utf-8") == "原正文"


