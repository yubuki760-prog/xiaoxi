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
    assert row["pending_s2"] is True and row["can_decide_s2"] is True
    assert row["outline_path"].endswith("ch2.json")

    hard = chapter_row(3, {
        **record, "failure_history": [{"error_type": "provider_unavailable"}],
    })
    assert hard["can_decide_s2"] is False and "硬阻断" in hard["decision_hint"]
    limited = chapter_row(4, record, consecutive_missing=2)
    assert limited["can_decide_s2"] is False and "上限" in limited["decision_hint"]
    assert "请先查看缺失原因并处理" in limited["decision_hint"]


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
