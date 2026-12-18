"""写作 CLI 与延迟启动装配契约；不启动真实模型或主窗口。"""
from __future__ import annotations

import ast
import json
from io import StringIO
from pathlib import Path

import pytest

from core.writing_cli import run_writing_cli

ROOT = Path(__file__).resolve().parent.parent


def test_main_defers_startup_and_has_no_pre_gui_controller():
    source = (ROOT / "main.py").read_text(encoding="utf-8")
    ast.parse(source)
    gui_index = source.index("CompleteAssistantGUI(root")
    pre_gui = source[:gui_index]
    assert "AIController(" not in pre_gui
    assert "startup_result=startup_result" not in source
    assert "run_deferred_startup(" in source
    assert "startup_thread.start()" in source
    assert "startup_thread.join(timeout=2.0)" in source
    # 两处旧 CLI 降级循环都必须能处理 EOF。
    assert source.count("except (EOFError, KeyboardInterrupt)") >= 1 or source.count("except EOFError") >= 2


def test_packaging_entry_routes_writing_and_propagates_exit_code():
    source = (ROOT / "packaging" / "xiaoxi_entry.py").read_text(encoding="utf-8")
    assert 'sys.argv[1] == "writing"' in source
    assert 'contextlib.redirect_stdout(sys.stderr) if _writing_json' in source
    assert "return writing_cli_main(sys.argv[1:])" in source
    assert "raise SystemExit(main())" in source
    assert "sys.path.insert(0, str(BASE_DIR))" in source


def test_run_writing_cli_projects_does_not_import_controller(monkeypatch, tmp_path):
    imported = []
    real_import = __import__

    def guarded_import(name, *args, **kwargs):
        if name == "core.ai_controller" or name.startswith("core.ai_controller."):
            imported.append(name)
            message = "projects must not construct AIController"
            raise AssertionError(message)
        return real_import(name, *args, **kwargs)

    from core import paths

    monkeypatch.setattr(paths, "NOVEL_PROJECTS_DIR", tmp_path / "novels")
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("builtins.__import__", guarded_import)
    output = StringIO()
    code = run_writing_cli(["writing", "projects", "--json"], stdout=output)
    assert code == 0
    assert json.loads(output.getvalue())["data"]["projects"] == []
    assert imported == []


@pytest.mark.parametrize("argv", [
    ["full", "--start", "not-int", "--json"],
    ["next", "--chapter", "not-int", "--json"],
    ["project", "show", "--unknown", "--json"],
    ["unknown", "--json"],
])
def test_json_argparse_errors_are_structured(argv):
    output = StringIO()
    assert run_writing_cli(argv, stdout=output) == 2
    payload = json.loads(output.getvalue())
    assert payload["ok"] is False
    assert payload["status"] == "invalid_arguments"
    assert payload["message"]


def test_writing_center_disabled_blocks_only_new_entry(monkeypatch):
    import core.writing_cli as writing_cli

    monkeypatch.setattr("core.config.WRITING_CENTER_ENABLED", False)
    output = StringIO()
    commands = type("Commands", (), {"execute": lambda *_args: (_ for _ in ()).throw(AssertionError("must not execute"))})()
    code = writing_cli.WritingCLI(commands, stdout=output).run(["full", "--yes"])
    assert code == 4
    payload = json.loads(output.getvalue())
    assert payload["status"] == "writing_center_disabled"

    import core.gui as gui

    app = object.__new__(gui.CompleteAssistantGUI)
    assert app.open_writing_center() is None


def test_entry_contract_detects_injected_missing_cli_and_handler(tmp_path):
    import importlib
    import shutil
    import sys

    tools_dir = ROOT / "tools"
    sys.path.insert(0, str(tools_dir))
    try:
        contract = importlib.import_module("check_writing_entry_contract")
    finally:
        sys.path.pop(0)

    relative_files = [
        "core/writing_command_service.py",
        "core/ai_controller_writing_entry_mixin.py",
        "core/writing_cli.py",
        "core/gui.py",
        "packaging/xiaoxi_entry.py",
        "packaging/xiaoxi.spec",
        "core/hotkey_manager.py",
    ]
    for relative in relative_files:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
    baseline = contract.audit(tmp_path)
    assert baseline["ok"] is True, baseline["findings"]

    cli_path = tmp_path / "core/writing_cli.py"
    cli_path.write_text(
        cli_path.read_text(encoding="utf-8").replace('stop = sub.add_parser("stop")', 'stop = sub.add_parser("halt")'),
        encoding="utf-8",
    )
    adapter_path = tmp_path / "core/ai_controller_writing_entry_mixin.py"
    adapter_path.write_text(
        adapter_path.read_text(encoding="utf-8").replace('"task.stop": handler', '"task.halt": handler'),
        encoding="utf-8",
    )
    broken = contract.audit(tmp_path)
    codes = {(item["surface"], item["code"]) for item in broken["findings"] if item["severity"] == "error"}
    assert ("cli", "missing_command") in codes
    assert ("handler", "missing_handler") in codes
    assert broken["ok"] is False


def test_deferred_startup_reuses_controller_and_contains_optional_failure():
    from core.startup_learning import run_deferred_startup

    class Learning:
        def is_first_run_completed(self):
            return True

    class Controller:
        def __init__(self):
            self.learning_engine = Learning()
            self.calls = []

        def startup(self, *, learning_time_minutes):
            self.calls.append(learning_time_minutes)
            return {"plugins_loaded": 2, "rules_loaded": 3}

    controller = Controller()
    result = run_deferred_startup(
        controller, learning_time=0, enable_downloads=False,
    )
    assert result["success"] is True
    assert result["plugins_loaded"] == 2
    assert controller.calls == [0]

    class Broken(Controller):
        def startup(self, *, learning_time_minutes):
            message = "optional scan failed"
            raise RuntimeError(message)

    failed = run_deferred_startup(Broken(), enable_downloads=False)
    assert failed["success"] is False
    assert "optional scan failed" in failed["error"]
