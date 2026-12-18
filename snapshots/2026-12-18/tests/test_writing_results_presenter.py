"""结果中心状态映射：非正式标识、路径与 S2 决策门禁。"""
from __future__ import annotations

from core.writing_results_presenter import chapter_row, present_run_results


def test_all_result_categories_have_honest_nonformal_labels():
    states = [
        "passed", "secondary_prose", "secondary_outline", "failed",
        "missing", "locally_modified", "legacy_unverified",
    ]
    rows = [chapter_row(index, {"state": state, "accepted": state == "passed"}) for index, state in enumerate(states, 1)]
    assert [row["category"] for row in rows] == [
        "formal", "secondary_prose", "secondary_outline", "failed",
        "missing", "user", "user",
    ]
    assert "非正式" in rows[1]["label"]
    assert "不是正文" in rows[2]["label"]
    assert all(not row["accepted"] for row in rows[1:])


def test_s2_pending_decision_gates_and_resource_paths():
    record = {
        "state": "secondary_outline", "dependency_decision": "pending",
        "outline_path": "system/outlines/ch2.json", "accepted": False,
        "failure_history": [{"error_type": "dependency_blocked"}],
    }
    row = chapter_row(2, record)
    assert row["pending_s2"] is True
    assert row["can_decide_s2"] is True
    assert row["outline_path"].endswith("ch2.json")

    hard = chapter_row(3, {
        **record, "failure_history": [{"error_type": "provider_unavailable"}],
    })
    assert hard["can_decide_s2"] is False
    assert "硬阻断" in hard["decision_hint"]
    limited = chapter_row(4, record, consecutive_missing=2)
    assert limited["can_decide_s2"] is False
    assert "上限" in limited["decision_hint"]
    assert "请先查看缺失原因并处理" in limited["decision_hint"]


def test_invalid_consecutive_missing_does_not_break_results_or_block_s2():
    run = {
        "run_id": "run-bad-counter",
        "degradation": {"consecutive_missing": "bad", "last_diagnosis": "保留诊断"},
        "chapters": {"2": {
            "state": "secondary_outline",
            "dependency_decision": "pending",
            "failure_history": [{"error_type": "dependency_blocked"}],
        }},
    }

    result = present_run_results(run)

    assert result["last_diagnosis"] == "保留诊断"
    assert result["rows"][0]["can_decide_s2"] is True
    assert result["counts"]["s2_pending"] == 1


def test_negative_consecutive_missing_is_treated_as_zero():
    row = chapter_row(2, {
        "state": "secondary_outline",
        "dependency_decision": "pending",
    }, consecutive_missing=-5)
    assert row["can_decide_s2"] is True


def test_empty_run_has_same_complete_payload_as_existing_run():
    result = present_run_results(None)

    assert result["rows"] == []
    assert result["counts"] == {}
    assert result["run"] is None
    assert result["report_paths"] == {"json": "", "markdown": ""}
    assert result["last_diagnosis"] is None

def test_accepted_result_coverage_comes_only_from_same_hash_report(tmp_path):
    import json

    from core.writing_results_assembly import merge_project_chapters

    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    accepted_hash = "b" * 64
    report = chapter_dir / "质检报告.json"
    report.write_text(json.dumps({
        "scores": {
            "source_hash": accepted_hash, "score": 87, "coverage": 0.76,
            "score_basis": "partial",
            "unverified": [{"check": "genre", "reason": "检查未完成"}],
        },
    }), encoding="utf-8")
    record = {
        "state": "accepted_ai", "accepted": True, "score": 87.0,
        "accepted_hash": accepted_hash, "candidate_hash": accepted_hash,
    }

    chapters = merge_project_chapters(object(), str(tmp_path), {"1": record})
    assert chapters["1"]["coverage"] == 0.76
    assert chapters["1"]["score_basis"] == "partial"
    assert chapters["1"]["unverified"] == [{"check": "genre", "reason": "检查未完成"}]
    row = chapter_row(1, chapters["1"])
    assert row["score_basis"] == "partial"
    assert row["unverified"][0]["check"] == "genre"
    assert row["quality_scope_label"] == "部分评分覆盖，未核验项不代表通过"

    report.write_text(json.dumps({
        "scores": {
            "source_hash": "c" * 64, "score": 60, "coverage": 0.31,
            "score_basis": "partial", "unverified": [{"check": "stale"}],
        },
    }), encoding="utf-8")
    chapters = merge_project_chapters(object(), str(tmp_path), {"1": record})
    assert chapters["1"]["coverage"] is None
    assert chapters["1"]["score_basis"] == ""
    assert chapters["1"]["unverified"] == []


def test_present_run_results_counts_and_run_metadata():
    run = {
        "run_id": "run-1", "status": "blocked", "current_chapter": 2,
        "target": {"start": 1, "end": 3}, "owner": "worker", "version": 4,
        "degradation": {"consecutive_missing": 1},
        "chapters": {
            "1": {"state": "passed", "accepted": True},
            "2": {
                "state": "secondary_outline", "dependency_decision": "pending",
                "failure_history": [{"error_type": "dependency_blocked"}],
            },
        },
    }
    result = present_run_results(run)
    assert result["counts"]["formal"] == 1
    assert result["counts"]["secondary_outline"] == 1
    assert result["counts"]["s2_pending"] == 1
    assert result["run"]["run_id"] == "run-1"
    assert result["rows"][1]["chapter"] == 2
