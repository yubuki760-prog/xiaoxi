"""旧兼容健康报告对损坏清单与无效路径必须诚实统计"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.legacy_compatibility_upgrader import LegacyCompatibilityUpgrader


def test_health_report_tolerates_invalid_manifest_containers(tmp_path):
    from core.system_health_upgrader import SystemHealthUpgrader

    manifest = tmp_path / "data" / "system_health" / "legacy_compatibility_manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    upgrader = SystemHealthUpgrader(tmp_path)

    for payload in ("null", "[]", '{"entries": null}', '{"entries": {}}'):
        manifest.write_text(payload, encoding="utf-8")
        assert upgrader._load_managed_legacy_entries() == {}
        report = upgrader.run(auto_fix=False)
        assert report["summary"]["managed_legacy_candidate_count"] == 0
        assert report["summary"]["unmanaged_legacy_candidate_count"] == 0


def test_health_report_counts_only_current_valid_managed_paths(tmp_path):
    from core.system_health_upgrader import SystemHealthUpgrader

    manifest = tmp_path / "data" / "system_health" / "legacy_compatibility_manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"entries": [
        {"path": "core/old.py", "managed": True},
        {"path": "core/unmanaged.py", "managed": False},
        {"path": "", "managed": True},
        "bad",
    ]}), encoding="utf-8")

    assert SystemHealthUpgrader(tmp_path)._load_managed_legacy_entries() == {
        "core/old.py": {"path": "core/old.py", "managed": True}
    }

    core_dir = tmp_path / "core"
    core_dir.mkdir()
    (core_dir / "old.py").write_text('"""旧版兼容。"""\n', encoding="utf-8")
    (core_dir / "new.py").write_text('"""包含旧版字样的未登记模块。"""\n', encoding="utf-8")
    report = SystemHealthUpgrader(tmp_path).run(auto_fix=False)
    assert report["summary"]["managed_legacy_candidate_count"] == 1
    assert report["summary"]["unmanaged_legacy_candidate_count"] == 1
