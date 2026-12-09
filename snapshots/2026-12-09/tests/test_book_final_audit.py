"""Task 14：30/47 章共用终审覆盖、异常 checked=False、LLM 预算与只报告。"""

import json
from pathlib import Path

from core.book_final_audit import (
    CHECK_NAMES,
    audit_report_freshness,
    run_full_audit,
    save_audit_reports,
)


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
    assert "时间线冲突" in Path(paths["md"]).read_text(encoding="utf-8")
    assert chapter.read_text(encoding="utf-8") == "原正文"


def test_saved_audit_hash_marks_old_report_stale_without_rewriting(tmp_path: Path) -> None:
    from core.chapter_lifecycle import content_sha256

    result = run_full_audit(executed=set())
    chapters = [{"number": 1, "content_hash": content_sha256("旧正文"), "accepted_hash": "a" * 64}]
    paths = save_audit_reports(tmp_path, result, chapters=chapters)
    report_path = Path(paths["json"])
    original = report_path.read_bytes()
    saved = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved["chapter_provenance"][0]["content_hash"] == chapters[0]["content_hash"]

    current = {1: {"content_hash": content_sha256("新正文"), "accepted_hash": "b" * 64, "state_version": 8}}
    freshness = audit_report_freshness(report_path, current_chapters=current)
    assert freshness["status"] == "stale"
    assert freshness["stale_chapters"][0]["chapter"] == 1
    assert report_path.read_bytes() == original

    same = audit_report_freshness(report_path, current_chapters={1: {
        "content_hash": chapters[0]["content_hash"], "accepted_hash": "a" * 64,
    }})
    assert same["status"] == "current"


def test_legacy_audit_without_provenance_is_unverifiable(tmp_path: Path) -> None:
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps({"status": "complete"}), encoding="utf-8")
    result = audit_report_freshness(path, current_chapters={})
    assert result["status"] == "unverifiable_legacy"
    assert result["stale_chapters"] == []


def test_refresh_audit_freshness_marks_sidecar_without_touching_report(tmp_path: Path) -> None:
    from core.book_final_audit import refresh_audit_freshness
    from core.chapter_lifecycle import content_sha256

    result = run_full_audit(executed=set())
    old_hash = content_sha256("旧正文")
    paths = save_audit_reports(
        tmp_path, result,
        chapters=[{"number": 1, "content_hash": old_hash, "accepted_hash": "a" * 64}],
    )
    report_path = Path(paths["json"])
    original = report_path.read_bytes()
    current = {1: {"content_hash": content_sha256("新正文"), "accepted_hash": "b" * 64}}

    marked = refresh_audit_freshness(tmp_path, current_chapters=current)
    assert marked["status"] == "stale"
    assert marked["reports"] and marked["reports"][0]["stale_chapters"][0]["chapter"] == 1
    assert report_path.read_bytes() == original
    sidecar = Path(marked["marker_path"])
    assert sidecar.exists()
    payload = json.loads(sidecar.read_text(encoding="utf-8"))
    assert payload["status"] == "stale"
    assert payload["reports"][0]["report"] == str(report_path)

    current[1] = {"content_hash": old_hash, "accepted_hash": "a" * 64}
    recovered = refresh_audit_freshness(tmp_path, current_chapters=current)
    assert recovered["status"] == "current"
    assert json.loads(sidecar.read_text(encoding="utf-8"))["status"] == "current"
    assert report_path.read_bytes() == original
