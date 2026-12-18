"""终审报告 hash 时效与旧报告不可验证契约。"""

import json
from pathlib import Path

from core.book_final_audit import audit_report_freshness, run_full_audit, save_audit_reports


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


def test_provenance_row_without_hash_is_unverifiable_not_current(tmp_path: Path) -> None:
    path = tmp_path / "no-identity.json"
    path.write_text(json.dumps({"chapter_provenance": [{"chapter": 1}]}), encoding="utf-8")
    result = audit_report_freshness(path, current_chapters={1: {"content_hash": "a" * 64}})
    assert result["status"] == "unverifiable"
    assert result["stale_chapters"] == [{"chapter": 1, "reason": "content_identity_missing"}]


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
