"""AC-12：工作包逐状态收录、严格/标注合订与 S1/S2 隔离矩阵。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def _package_adapter(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    return ActiveChainBookAdapter(object(), {"title": "测试书"}, project_dir=tmp_path / "project")


def _package_report(adapter, states):
    from core.chapter_lifecycle import content_sha256

    chapters = {}
    for number, state in states.items():
        directory = Path(adapter.layout.chapter_dir(number))
        directory.mkdir(parents=True, exist_ok=True)
        record = {
            "state": state,
            "accepted": state not in {"failed", "missing", "secondary_prose", "secondary_outline"},
        }
        if state not in {"secondary_outline", "missing"}:
            name = "失败候选.md" if state == "failed" else "正文.md"
            source = directory / name
            source.write_text(f"第{number}章正文", encoding="utf-8")
            record["filepath"] = str(source)
            if state not in {"failed", "secondary_prose"}:
                record["content_hash"] = content_sha256(source.read_text(encoding="utf-8-sig"))
        elif state == "secondary_outline":
            source = directory / "次级产出_章纲.json"
            source.write_text('{"beat": "章纲"}', encoding="utf-8")
            record["outline_path"] = str(source)
        chapters[str(number)] = record
    counts = {state: list(states.values()).count(state) for state in set(states.values())}
    return {"target": {"start": 1, "end": max(states)}, "counts": counts, "chapters": chapters}


@pytest.mark.parametrize("state", ["tolerated", "exempt", "locally_modified", "legacy_unverified"])
def test_labeled_states_never_promote_strict_formal(tmp_path, state):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: state})
    report["counts"].update(secondary_prose=0, secondary_outline=0)
    result = adapter.export_work_package({"run_id": f"label-{state}", "task_id": "t"}, report, [])
    manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))

    assert result["success"] is True
    assert result["formal_complete"] is False
    assert result["formal_manuscript"] == ""
    assert result["formal_export"]["exported"] == []
    assert result["complete_with_labels"] is True
    assert result["delivery_status"] == "complete_with_labels"
    assert manifest["complete_with_labels"] is True
    assert manifest["formal_complete"] is False
    assert manifest["chapters"][0]["state"] == state
    labeled = Path(result["labeled_manuscript"]).read_text(encoding="utf-8")
    assert "第1章正文" in labeled
    record = manifest["labeled_export"]["manifest"]["chapters"][0]
    assert record["quality_status"] == state
    assert record["source_status"] in {"accepted_ai", "locally_modified", "legacy_unverified"}
    expected_label = {
        "tolerated": "质量豁免：tolerated", "exempt": "质量豁免：exempt",
        "locally_modified": "用户本地修改：未经新质量验收",
        "legacy_unverified": "未经新质量验收的标注稿",
    }[state]
    assert expected_label in labeled


@pytest.mark.parametrize(
    "state",
    ["needs_review", "draft", "candidate", "secondary_outline", "failed", "missing"],
)
def test_unfinished_states_excluded_from_both_manuscripts(tmp_path, state):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: state})
    result = adapter.export_work_package(
        {"run_id": f"unfinished-{state}", "task_id": "t"}, report, [],
    )

    assert result["formal_complete"] is False
    assert result["complete_with_labels"] is False
    assert result["delivery_status"] == "incomplete_work_package"
    assert result["formal_export"]["exported"] == []
    assert result["labeled_export"]["exported"] == []
    assert result["formal_manuscript"] == ""
    assert not result["labeled_manuscript"]


def test_verified_only_counts_needs_review_as_missing(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: "passed", 2: "needs_review"})

    result = adapter.export_work_package(
        {"run_id": "verified-missing", "task_id": "t"}, report, [],
    )

    assert result["formal_export"]["exported"] == [1]
    assert any(
        item["chapter"] == 2 and item["reason"] == "state_needs_review"
        for item in result["formal_export"]["missing"]
    )
    assert result["formal_export"]["complete"] is False
    assert result["formal_complete"] is False


def test_full_state_matrix_keeps_s1_s2_out_of_manuscripts(tmp_path):
    expected = {
        "passed": (True, True), "accepted_ai": (True, True), "accepted_user": (True, True),
        "tolerated": (False, True), "exempt": (False, True),
        "locally_modified": (False, True), "legacy_unverified": (False, True),
        "needs_review": (False, False), "draft": (False, False),
        "candidate": (False, False), "secondary_prose": (False, True),
        "secondary_outline": (False, False), "failed": (False, False), "missing": (False, False),
    }
    adapter = _package_adapter(tmp_path)
    for state, (strict, labeled) in expected.items():
        report = _package_report(adapter, {1: state})
        from core.book_export_service import eligibility

        candidates = adapter._collect_export_chapters(report, strict_only=True)
        assert len(candidates) == 1
        assert eligibility(candidates[0], mode="strict_formal")[0] is strict, state
        assert eligibility(candidates[0], mode="labeled_work_package")[0] is labeled, state
        if labeled:
            assert candidates[0].review_state == state

    states = {
        1: "passed", 2: "tolerated", 3: "exempt", 4: "locally_modified",
        5: "legacy_unverified", 6: "secondary_prose", 7: "secondary_outline",
        8: "failed", 9: "missing",
    }
    result = adapter.export_work_package(
        {"run_id": "full-matrix", "task_id": "t"}, _package_report(adapter, states), [],
    )
    manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
    strict_md = next(
        path for path in result["formal_export"]["output_paths"] if path.endswith(".md")
    )
    strict_text = Path(strict_md).read_text(encoding="utf-8")
    labeled_text = Path(result["labeled_manuscript"]).read_text(encoding="utf-8")
    assert "第1章正文" in strict_text
    assert all(f"第{n}章正文" not in strict_text for n in range(2, 10))
    assert all(f"第{n}章正文" in labeled_text for n in range(1, 7))
    assert all(f"第{n}章正文" not in labeled_text for n in range(7, 10))
    assert result["formal_complete"] is False and result["complete_with_labels"] is False
    assert manifest["s1_in_formal"] is False and manifest["s2_counted_as_prose"] is False
    assert len(manifest["chapters"]) == 9


def test_ten_formal_ten_s1_labeled_book_is_complete_but_formal_is_not(tmp_path):
    adapter = _package_adapter(tmp_path)
    states = {number: ("passed" if number % 2 else "secondary_prose") for number in range(1, 21)}
    result = adapter.export_work_package(
        {"run_id": "ten-formal-ten-s1", "task_id": "t"},
        _package_report(adapter, states), [],
    )
    manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
    strict_text = Path(result["formal_manuscript"] or (Path(result["root"]) / "严格formal合订" / "测试书_合订.md")).read_text(encoding="utf-8")
    labeled_text = Path(result["labeled_manuscript"]).read_text(encoding="utf-8")

    assert result["formal_complete"] is False
    assert result["complete"] is False
    assert result["labeled_complete"] is True
    assert result["delivery_status"] == "complete_with_secondary"
    assert result["exported_count"] == 20
    assert result["work_package_count"] == 20
    assert len(result["formal_export"]["exported"]) == 10
    assert len(result["formal_export"]["missing"]) == 10
    assert all(item["reason"] == "state_secondary_prose" for item in result["formal_export"]["missing"])
    assert result["labeled_export"]["missing"] == []
    assert labeled_text.count("<!-- xiaoxi-chapter:") == 20
    assert labeled_text.count("【S1次级正文") == 10
    assert strict_text.count("<!-- xiaoxi-chapter:") == 10
    assert "【S1次级正文" not in strict_text
    assert manifest["labeled_complete"] is True
    assert manifest["complete"] is False
    assert manifest["formal_export"]["complete"] is False
    assert manifest["labeled_export"]["complete"] is True


def test_labeled_mode_requires_every_target_chapter(tmp_path):
    from core.book_export_service import ExportChapter, export_book

    chapter = ExportChapter(
        number=1, title="第一章", content="正文",
        source_status="accepted_ai", quality_status="passed",
    )
    result = export_book(
        [chapter], tmp_path, formats=("md",), expected_chapters=[1, 2],
    )

    assert result.success is True
    assert result.complete is False
    assert result.exported == [1]
    assert result.missing == [{"chapter": 2, "reason": "missing_planned_chapter"}]
    assert result.manifest["combined_chapter_count"] == 1
    assert result.manifest["expected_chapters"] == [1, 2]
