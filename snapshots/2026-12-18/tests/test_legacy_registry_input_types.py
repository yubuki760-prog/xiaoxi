"""旧版兼容注册表加载时必须隔离坏字段并保留可用条目。"""
from __future__ import annotations

import json

from core.legacy_compatibility_registry import LegacyCompatibilityRegistry


def test_registry_load_normalizes_bad_entry_field_types(tmp_path):
    registry_path = tmp_path / "registry.json"
    registry_path.write_text(json.dumps({"entries": {
        "core/ok.py": {
            "path": ["not", "a", "path"], "managed": "false", "tags": "not-a-list",
            "notes": None, "category": ["bad"],
        },
        "core/fallback.py": {"path": "", "managed": 0, "tags": ["kept", 3]},
        "core/unhashable.py": {"path": {"bad": "dict"}},
    }}), encoding="utf-8")

    registry = LegacyCompatibilityRegistry(registry_path)

    assert len(registry.all_entries()) == 3
    assert registry.get_entry("core/unhashable.py") is not None
    ok = registry.get_entry("core/ok.py")
    assert ok is not None
    assert ok.path == "core/ok.py"
    assert ok.managed is False
    assert ok.tags == []
    assert ok.notes == ""
    fallback = registry.get_entry("core/fallback.py")
    assert fallback is not None
    assert fallback.managed is False
    assert fallback.tags == ["kept"]
    assert registry.get_statistics()["managed"] == 1
