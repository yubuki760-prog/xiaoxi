"""版本数据自修复函数必须返回真实修复数，供调用方避免重复报警。"""

from __future__ import annotations

import json

import core as core_pkg
import core.version_registry as version_registry


class _SyncStub:
    def __init__(self, version):
        self.version = version

    def scan_all_modules(self, include_special=False):
        return {"demo_module": {"version": self.version, "layer": "core"}}


def test_autofix_returns_count_and_updates_registry(tmp_path, monkeypatch):
    data_path = tmp_path / "version_data.json"
    data_path.write_text(
        json.dumps({"modules": {"demo_module": {"version": "1.0.0"}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(core_pkg, "__file__", str(tmp_path / "__init__.py"))
    monkeypatch.setattr(version_registry, "_global_registry", None)
    verify = {"mismatches": [{"module_id": "demo_module"}], "missing_from_registry": []}

    fixed = core_pkg._auto_fix_version_issues(_SyncStub("2.0.0"), verify)

    assert fixed == 1
    saved = json.loads(data_path.read_text(encoding="utf-8"))
    assert saved["modules"]["demo_module"]["version"] == "2.0.00"


def test_autofix_returns_zero_when_write_input_invalid(tmp_path, monkeypatch):
    data_path = tmp_path / "version_data.json"
    data_path.write_text("not-json", encoding="utf-8")
    monkeypatch.setattr(core_pkg, "__file__", str(tmp_path / "__init__.py"))

    fixed = core_pkg._auto_fix_version_issues(_SyncStub("2.0.0"), {})

    assert fixed == 0
