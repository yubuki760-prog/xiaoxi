"""TR-8.2：hash 篡改或缺章时，工作包不得被判为完整。"""

from __future__ import annotations

from pathlib import Path

from tests.test_ac12_export_matrix import _package_adapter, _package_report


def test_tampered_formal_content_hash_cannot_complete_export(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: "passed", 2: "passed"})
    result = adapter.export_work_package(
        {"run_id": "hash-before", "task_id": "t"}, report, [],
    )
    assert result["formal_complete"] is True

    first_path = Path(report["chapters"]["1"]["filepath"])
    first_path.write_text("第1章正文被外部篡改", encoding="utf-8")
    result = adapter.export_work_package(
        {"run_id": "hash-after", "task_id": "t"}, report, [],
    )

    assert result["formal_complete"] is False
    assert result["complete"] is False
    assert 1 not in result["formal_export"]["exported"]
    failures = result["formal_export"]["missing"] + result["formal_export"]["failed"]
    assert any(item["chapter"] == 1 for item in failures)


def test_one_missing_target_chapter_keeps_combined_count_and_complete_false(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {number: "passed" for number in range(1, 21)})
    report["chapters"]["20"]["state"] = "missing"
    report["chapters"]["20"]["filepath"] = str(
        Path(adapter.layout.chapter_dir(20)) / "正文.md",
    )
    result = adapter.export_work_package(
        {"run_id": "one-missing", "task_id": "t"}, report, [],
    )

    assert result["formal_complete"] is False
    assert result["complete"] is False
    assert result["combined_chapter_count"] == 19
    assert len(result["formal_export"]["missing"]) == 1
    assert result["formal_export"]["missing"][0]["chapter"] == 20
