"""候选列表含坏项时，全量/增量报告必须显式带 input_errors，而非假成功。"""
from __future__ import annotations

import json

from core.legacy_compatibility_upgrader import LegacyCompatibilityUpgrader


def _upgrader(tmp_path):
    upgrader = LegacyCompatibilityUpgrader(tmp_path)
    path = upgrader.output_dir / "duplicate_legacy_candidates.json"
    path.write_text(json.dumps({"candidates": [
        {"path": "core/example.py", "category": "legacy_compat"},
        "bad-row",
        {"category": "missing-path"},
    ]}), encoding="utf-8")
    return upgrader


def test_full_run_marks_invalid_candidate_entries(tmp_path):
    report = _upgrader(tmp_path).run()

    assert report["summary"]["candidate_count"] == 1
    assert report["summary"]["invalid_candidate_count"] == 2
    assert report["success"] is False
    assert "invalid_candidate_entries:2" in report["input_errors"]


def test_incremental_marks_invalid_candidate_entries(tmp_path):
    report = _upgrader(tmp_path).run_incremental()

    assert report["new_entries"] == 1
    assert report["success"] is False
    assert report["input_errors"] == ["invalid_candidate_entries:2"]
