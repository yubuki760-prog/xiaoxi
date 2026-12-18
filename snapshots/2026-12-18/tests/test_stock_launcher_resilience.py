"""P315: stock launcher must degrade visibly on bad config and probe failures."""

from __future__ import annotations

import importlib
import sys

import pytest

from core import stock_launcher


@pytest.mark.parametrize("payload", ["[]", "null", '"bad"', "7"])
def test_non_mapping_config_falls_back_to_defaults(tmp_path, monkeypatch, payload):
    config_file = tmp_path / "stock_launcher.json"
    config_file.write_text(payload, encoding="utf-8")
    monkeypatch.setattr(stock_launcher, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(stock_launcher, "CONFIG_FILE", config_file)

    config = stock_launcher.StockLauncherConfig()

    assert isinstance(config.raw, dict)
    assert config.get("last_scan_count") == stock_launcher.DEFAULT_CONFIG["last_scan_count"]
    assert config.get("preferred_sources") == stock_launcher.DEFAULT_CONFIG["preferred_sources"]


def test_progress_invalid_values_keep_last_valid_progress():
    bridge = stock_launcher.StartupProgressBridge()
    bridge.update("half", 0.4)

    for value in ("bad", None, float("nan"), float("inf")):
        bridge.update("bad", value)
        assert bridge.progress == pytest.approx(0.4)

    bridge.update("clamped", 9)
    assert bridge.progress == 1.0


def test_preflight_probe_exception_becomes_failed_check(monkeypatch):
    def _boom():
        raise OSError("probe crashed")

    monkeypatch.setattr(stock_launcher, "_check_python_version", _boom)
    for name in (
        "_check_tkinter", "_check_network", "_check_data_sources", "_check_reports_dir",
    ):
        monkeypatch.setattr(stock_launcher, name, lambda: (True, "ok"))

    result = stock_launcher.run_preflight()

    assert result.passed is False
    assert len(result.checks) == 5
    assert result.checks[0]["passed"] is False
    assert "probe crashed" in result.checks[0]["detail"]


def test_data_source_probe_actually_imports_module(monkeypatch):
    # 复现全量套件顺序：先前导入会在 core 包上留下属性，不能据此判定模块仍可导入。
    importlib.import_module("core.stock_multi_source")
    monkeypatch.setitem(sys.modules, "core.stock_multi_source", None)

    ok, detail = stock_launcher._check_data_sources()

    assert ok is False
    assert "导入失败" in detail


def test_non_string_token_is_normalized_for_environment(tmp_path):
    context = stock_launcher.StockAppContext(project_root=tmp_path)
    context.config._data["tushare_token"] = 12345

    context._setup_env()

    assert context.env["TUSHARE_TOKEN"] == "12345"
