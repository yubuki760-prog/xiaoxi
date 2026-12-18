"""BookRun 最终 JSON/Markdown 必须给出同一 delivery_complete 总交付布尔。"""
from __future__ import annotations

import json
from types import SimpleNamespace

from core.book_run_export import BookRunExportMixin


def _write_report(tmp_path, *, formal: bool, words_met: bool):
    exporter = object.__new__(BookRunExportMixin)
    exporter.layout = SimpleNamespace(export_dir=tmp_path)
    run = {"run_id": "r-delivery", "task_id": "t-1"}
    report = {
        "run_id": "r-delivery", "task_id": "t-1", "status": "completed",
        "delivery_status": "complete_with_secondary", "counts": {}, "chapters": {},
        "formal_complete": formal,
    }
    export = {"formal_complete": formal, "complete": formal}
    words = {"target_met": words_met, "actual_words": 30000}
    result = exporter._copy_final_report(run, report, {}, words, export, [])
    json_path = tmp_path / "BookRun_r-delivery_最终报告.json"
    payload = json.loads(json_path.read_text(encoding="utf-8-sig"))
    markdown = json_path.with_suffix(".md").read_text(encoding="utf-8")
    return result, payload, markdown


def test_incomplete_formal_or_words_means_delivery_false(tmp_path):
    _, payload, markdown = _write_report(tmp_path, formal=False, words_met=False)

    assert payload["delivery_complete"] is False
    assert payload["delivery_facts"]["formal_complete"] is False
    assert payload["delivery_facts"]["word_target_met"] is False
    assert "总交付完整：False" in markdown


def test_formal_and_word_target_met_without_pending_projection_means_true(tmp_path):
    _, payload, markdown = _write_report(tmp_path, formal=True, words_met=True)

    assert payload["delivery_complete"] is True
    assert payload["delivery_facts"] == {
        "formal_complete": True,
        "word_target_met": True,
        "projection_complete": True,
        "delivery_complete": True,
    }
    assert "总交付完整：True" in markdown


def _formal_result():
    return SimpleNamespace(failed=[], missing=[])


def test_strict_formal_complete_rejects_missing_or_malformed_target():
    exporter = object.__new__(BookRunExportMixin)

    assert exporter._strict_formal_complete({}, _formal_result()) is False
    assert exporter._strict_formal_complete({"target": None}, _formal_result()) is False
    assert exporter._strict_formal_complete(
        {"target": {"start": "x", "end": 1}}, _formal_result(),
    ) is False
    assert exporter._strict_formal_complete(
        {"target": {"start": 2, "end": 1}}, _formal_result(),
    ) is False


def test_strict_formal_complete_requires_every_chapter_mapping_and_valid_counts():
    exporter = object.__new__(BookRunExportMixin)
    report = {
        "target": {"start": 1, "end": 2},
        "chapters": {"1": {"state": "passed"}, "2": None},
        "counts": {},
    }

    assert exporter._strict_formal_complete(report, _formal_result()) is False

    report["chapters"]["2"] = {"state": "accepted_ai"}
    report["counts"] = None
    assert exporter._strict_formal_complete(report, _formal_result()) is False

    report["counts"] = {"secondary_prose": "bad"}
    assert exporter._strict_formal_complete(report, _formal_result()) is False


def test_has_counts_bad_values_do_not_hide_secondary_output():
    exporter = object.__new__(BookRunExportMixin)

    assert exporter._has_counts(None, ("secondary_prose",)) is False
    assert exporter._has_counts({"secondary_prose": "bad"}, ("secondary_prose",)) is True
    assert exporter._has_counts({"secondary_prose": -1}, ("secondary_prose",)) is True


def test_invalid_target_is_an_export_failure_not_an_exception(tmp_path):
    exporter = object.__new__(BookRunExportMixin)
    dirs = exporter._work_package_dirs(tmp_path / "wp")
    errors = []

    manifest, failed = exporter._export_all_chapters({}, dirs, errors, [])

    assert manifest == []
    assert failed == [{"chapter": 0, "error": "invalid_report_target"}]
    assert errors

    formal, combined = exporter._export_formal_book({}, {}, tmp_path / "book")
    assert formal.success is False
    assert formal.failed[0]["error"] == "invalid_report_target"
    assert combined == ""
