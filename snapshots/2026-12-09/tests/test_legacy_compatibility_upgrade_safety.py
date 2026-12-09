"""旧版兼容迁移器的状态持久化与异常输入回归。"""
from __future__ import annotations

import json

from core.legacy_compatibility_registry import LegacyCompatibilityRegistry
from core.legacy_compatibility_upgrader import LegacyCompatibilityUpgrader


def _write_candidates(tmp_path, payload) -> None:
    system_dir = tmp_path / "data" / "system_health"
    system_dir.mkdir(parents=True, exist_ok=True)
    (system_dir / "duplicate_legacy_candidates.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def test_full_run_persists_entries_for_next_registry_load(tmp_path):
    _write_candidates(tmp_path, {"candidates": [{"path": "core/old.py", "category": "patch"}]})
    upgrader = LegacyCompatibilityUpgrader(tmp_path)

    report = upgrader.run()

    assert report["summary"]["managed_candidate_count"] == 1
    registry_path = tmp_path / "data" / "system_health" / "legacy_compatibility_registry.json"
    saved = json.loads(registry_path.read_text(encoding="utf-8"))
    assert set(saved["entries"]) == {"core/old.py"}
    revived = LegacyCompatibilityRegistry(registry_path)
    assert revived.get_entry("core/old.py").status == "active_patch_adapter"


def test_incremental_skips_unchanged_and_refreshes_changed_category(tmp_path):
    _write_candidates(tmp_path, {"candidates": [{"path": "core/old.py", "category": "patch"}]})
    upgrader = LegacyCompatibilityUpgrader(tmp_path)
    upgrader.run()
    upgrader.registry.save()

    assert upgrader.run_incremental()["new_entries"] == 0

    _write_candidates(tmp_path, {"candidates": [{"path": "core/old.py", "category": "stub_or_dummy"}]})
    changed = upgrader.run_incremental()
    assert changed["new_entries"] == 0
    assert changed["updated_entries"] == 1
    assert upgrader.registry.get_entry("core/old.py").status == "visible_fallback_adapter"


def test_malformed_candidate_and_skip_containers_are_isolated(tmp_path):
    _write_candidates(tmp_path, {"candidates": ["bad", {"path": "core/ok.py"}]})
    skip_path = tmp_path / "data" / "system_health" / "legacy_compatibility_skipped.json"
    skip_path.write_text(json.dumps([]), encoding="utf-8")
    upgrader = LegacyCompatibilityUpgrader(tmp_path)

    report = upgrader.run()

    assert report["summary"]["candidate_count"] == 1
    assert upgrader.get_statistics()["skipped_count"] == 0

    _write_candidates(tmp_path, [])
    invalid_report = upgrader.run()
    assert invalid_report["summary"]["candidate_count"] == 0
    assert invalid_report["success"] is False
    assert invalid_report["input_errors"] == ["invalid_candidates"]


def test_malformed_existing_registry_entries_are_ignored(tmp_path):
    registry_path = tmp_path / "data" / "system_health" / "legacy_compatibility_registry.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps({"entries": []}), encoding="utf-8")

    upgrader = LegacyCompatibilityUpgrader(tmp_path)

    assert upgrader.registry.all_entries() == []


def test_import_reports_invalid_shape_and_skips_non_dict_items(tmp_path):
    upgrader = LegacyCompatibilityUpgrader(tmp_path)
    source = tmp_path / "candidates.json"

    source.write_text(json.dumps([]), encoding="utf-8")
    invalid = upgrader.import_candidates(source)
    assert invalid["success"] is False
    assert invalid["error"] == "invalid_candidates"

    source.write_text(json.dumps({"candidates": ["bad", {"path": "core/a.py"}]}), encoding="utf-8")
    imported = upgrader.import_candidates(source)
    assert imported == {"success": True, "imported": 1, "total": 2}
    assert upgrader.registry.get_entry("core/a.py") is not None
