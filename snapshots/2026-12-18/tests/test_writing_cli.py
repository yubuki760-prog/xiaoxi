"""写作 CLI 参数、JSON、退出码与 EOF 行为。"""
from __future__ import annotations

import json
import sys
from io import StringIO

from core.writing_cli import EXIT_BLOCKED, EXIT_BUSY, EXIT_OK, WritingCLI
from core.writing_command_service import CommandResult


class Commands:
    def __init__(self):
        self.requests = []
        self.diagnostic_data = {"version": "1", "api_key": "[REDACTED]"}

    def execute(self, request):
        self.requests.append(request)
        if request.command_id == "task.stop":
            return CommandResult(False, "busy", "busy", {"current": {"owner": "x"}})
        if request.command_id == "audit.full":
            return CommandResult(True, "partial", "partial", {"status": "partial"})
        return CommandResult(True, "accepted", "ok", {"ok": True})

    def diagnostic(self):
        return self.diagnostic_data


def _cli(commands=None):
    output = StringIO()
    cli = WritingCLI(commands or Commands(), stdout=output)
    return cli, output


def test_help_lists_writing_commands():
    cli, output = _cli()
    assert cli.run(["help"]) == EXIT_OK
    assert "projects" in output.getvalue()
    assert "export" in output.getvalue()


def test_projects_json_and_switch_arguments():
    commands = Commands()
    cli, output = _cli(commands)
    assert cli.run(["projects", "--all", "--json"]) == EXIT_OK
    assert json.loads(output.getvalue())["status"] == "accepted"
    assert cli.run(["project", "switch", "p1", "--json"]) == EXIT_OK
    assert commands.requests[-1].command_id == "project.switch"
    assert commands.requests[-1].project_id == "p1"


def test_project_show_returns_single_current_project():
    class Projects:
        def get_project(self, project_id="", project_dir=""):
            if project_id == "missing":
                return None
            return type("Project", (), {
                "name": "当前书", "to_dict": lambda self: {"project_id": "p1"},
            })()

    class ShowCommands(Commands):
        project_service = Projects()

    cli, output = _cli(ShowCommands())
    assert cli.run(["project", "show", "--json"]) == EXIT_OK
    payload = json.loads(output.getvalue())
    assert payload["data"]["project"]["project_id"] == "p1"
    assert "projects" not in payload["data"]
    cli, output = _cli(ShowCommands())
    assert cli.run(["project", "show", "missing", "--json"]) == 1
    assert json.loads(output.getvalue())["status"] == "project_required"


def test_full_requires_yes_and_forwards_range():
    commands = Commands()
    cli, output = _cli(commands)
    assert cli.run(["full", "--start", "2", "--end", "20", "--json"]) == 2
    confirmation = json.loads(output.getvalue())
    assert confirmation["status"] == "confirmation_required"
    assert confirmation["next_actions"][0]["args"]["confirmed"] is True
    assert commands.requests == []
    output.seek(0)
    output.truncate(0)
    assert cli.run(["full", "--start", "2", "--end", "20", "--yes", "--json"]) == EXIT_OK
    request = commands.requests[-1]
    assert request.command_id == "writing.full"
    assert request.confirmed is True
    assert request.args["start"] == 2 and request.args["end"] == 20


def test_unverified_export_confirmation_is_json_and_skips_execute():
    commands = Commands()
    cli, output = _cli(commands)
    code = cli.run(["export", "--include-unverified", "--json"])
    assert code == 2
    payload = json.loads(output.getvalue())
    assert payload["status"] == "confirmation_required"
    assert payload["next_actions"][0]["command_id"] == "book.export"
    assert commands.requests == []


def test_busy_and_partial_exit_codes_and_json():
    cli, output = _cli()
    assert cli.run(["stop", "--yes", "--json"]) == EXIT_BUSY
    payload = json.loads(output.getvalue())
    assert payload["status"] == "busy"
    assert payload["data"]["current"]["owner"] == "x"
    cli, output = _cli()
    assert cli.run(["audit", "--json"]) == EXIT_BLOCKED
    assert json.loads(output.getvalue())["status"] == "partial"


def test_invalid_arguments_return_2_without_execution():
    commands = Commands()
    cli, _ = _cli(commands)
    assert cli.run(["full", "--start", "not-int"]) == 2
    assert commands.requests == []
    assert cli.run(["unknown"]) == 2


def test_real_entry_rejects_bad_arguments_before_controller_initialization(monkeypatch):
    import core.writing_cli as cli_module

    def forbidden_controller():
        raise AssertionError("invalid arguments must be rejected before AIController")

    monkeypatch.setattr("core.ai_controller.AIController", forbidden_controller)
    for argv in (["unknown"], ["next", "--chapter", "not-int"]):
        assert cli_module.run_writing_cli(argv, stdout=StringIO()) == 2


def test_real_entry_disabled_flag_precedes_invalid_arguments(monkeypatch):
    import core.writing_cli as cli_module

    monkeypatch.setattr("core.config.WRITING_CENTER_ENABLED", False)
    output = StringIO()

    code = cli_module.run_writing_cli(["definitely-unknown"], stdout=output)

    assert code == EXIT_BUSY
    assert json.loads(output.getvalue())["status"] == "writing_center_disabled"


def test_json_mode_redirects_controller_stdout_but_keeps_result_json(monkeypatch):
    import core.writing_cli as cli_module

    class Controller:
        def __init__(self):
            print("MODULE-INTEGRITY-NOISE")

        def writing_commands(self):
            return Commands()

    monkeypatch.setattr("core.ai_controller.AIController", Controller)
    stdout, stderr = StringIO(), StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)

    exit_code = cli_module.run_writing_cli(["status", "--json"], stdout=stdout)

    assert exit_code == EXIT_OK
    payload = json.loads(stdout.getvalue())
    assert payload["status"] == "accepted"
    assert "MODULE-INTEGRITY-NOISE" in stderr.getvalue()
    assert "MODULE-INTEGRITY-NOISE" not in stdout.getvalue()


def test_direct_script_entry_adds_repo_root_without_module_import_error(tmp_path):
    import os
    import subprocess
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "core" / "writing_cli.py"
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, str(script), "projects", "--json"],
        cwd=tmp_path, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60, check=False,
    )
    assert completed.returncode == EXIT_OK, completed.stderr[-4000:]
    assert "ModuleNotFoundError: No module named 'core'" not in completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["status"] == "ok"
    assert isinstance(payload["data"]["projects"], list)


def test_stdin_eof_exits_cleanly(monkeypatch):
    cli, output = _cli()

    def broken_input(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", broken_input)
    assert cli.repl() == EXIT_OK
    assert "再见" in output.getvalue()
