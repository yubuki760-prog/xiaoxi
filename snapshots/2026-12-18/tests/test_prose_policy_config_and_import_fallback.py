"""文风偏好配置登记与本地 JSON 可选导入容错。"""

from __future__ import annotations

import builtins
import json
from pathlib import Path

from core import prose_preference_policy as policy

ROOT = Path(__file__).resolve().parent.parent


def test_all_policy_config_keys_are_registered_in_defaults():
    from tools.config_audit import _config_literals

    managed, _, _ = _config_literals()
    defaults = json.loads((ROOT / "core" / "config_defaults.json").read_text(encoding="utf-8"))
    registered = set(defaults["config_py"])
    for name in policy.CONFIG_DEFAULTS:
        assert name in managed, f"{name} 必须是 config.py 可管理标量"
        assert name in registered, f"{name} 必须登记 config_defaults.json"


def test_invalid_project_settings_do_not_depend_on_local_json_import(
    tmp_path, monkeypatch,
):
    settings_dir = tmp_path / "system"
    settings_dir.mkdir()
    (settings_dir / "prose_settings.json").write_text("{bad", encoding="utf-8")
    real_import = builtins.__import__

    def block_local_json(name, *args, **kwargs):
        if name == "json":
            raise ImportError("simulated optional import failure")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", block_local_json)

    assert policy.load_project_overrides(tmp_path) == {}
