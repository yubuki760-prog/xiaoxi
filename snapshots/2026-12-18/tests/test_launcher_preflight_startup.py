"""启动器诊断与参数透传；使用隔离临时目录，不启动真实 GUI/模型。"""
from __future__ import annotations

import os
import sys
from typing import Any

from launcher import preflight


def _failing_main(root, marker: str = "launcher-test-marker") -> None:
    (root / "main.py").write_text(
        f"raise RuntimeError({marker!r})\n", encoding="utf-8"
    )


def test_early_exit_reports_returncode_and_new_log_tail(tmp_path, monkeypatch):
    # 窗口枚举是机器级全局的：隔离掉真实 GUI/并行分片残留窗口，避免误报“已在运行”。
    monkeypatch.setattr(preflight, "_window_pid_and_titles", lambda: (None, []))
    _failing_main(tmp_path)

    result = preflight.start_gui(tmp_path, {"exe": sys.executable})

    assert result["ok"] is False
    assert result["retries"] == 2
    assert "退出码" in result["message"]
    assert "Traceback" in result["message"]
    assert "launcher-test-marker" in result["message"]


def test_unrelated_window_does_not_mask_early_exit(tmp_path, monkeypatch):
    """其它筱溪窗口出现时，已崩溃子进程不得被报告为已启动（GI-568b1e）。"""
    _failing_main(tmp_path)
    calls = {"n": 0}

    def fake_window():
        calls["n"] += 1
        # 首次 status 预检无窗口；等待阶段出现一个与本进程 pid 不符的活窗口
        return (None, []) if calls["n"] == 1 else (os.getpid(), ["筱溪 - 智能助手"])

    monkeypatch.setattr(preflight, "_window_pid_and_titles", fake_window)

    result = preflight.start_gui(tmp_path, {"exe": sys.executable})

    assert result["ok"] is False
    assert result["retries"] == 2
    assert "launcher-test-marker" in result["message"]


def test_start_gui_appends_extra_args_without_mutating_caller(tmp_path, monkeypatch):
    calls = []
    return_codes = iter([7, 9])

    class FakeProc:
        pid = 4321

        def __init__(self):
            self.returncode = next(return_codes)

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

    def fake_popen(argv, **kwargs):
        calls.append((argv, kwargs))
        return FakeProc()

    monkeypatch.setattr(preflight.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(preflight, "_window_pid_and_titles", lambda: (0, []))
    monkeypatch.setattr(preflight, "status", lambda root: {"running": False})
    monkeypatch.setattr(preflight, "_process_create_ts", lambda pid: 0)
    monkeypatch.setattr(preflight, "_stop_pids", lambda root, pids: 0)
    monkeypatch.setattr(preflight.time, "sleep", lambda _seconds: None)
    args = ["--no-learning"]

    result = preflight.start_gui(
        tmp_path, {"exe": sys.executable}, extra_args=args
    )

    assert result["ok"] is False
    assert args == ["--no-learning"]
    assert len(calls) == 2
    assert "退出码 9" in result["message"]
    assert "退出码 7" not in result["message"]
    for argv, kwargs in calls:
        assert argv[1:] == ["main.py", *args]
        assert kwargs["cwd"] == str(tmp_path)


def test_later_timeout_does_not_keep_first_attempt_exit_code(tmp_path, monkeypatch):
    procs = []

    class FakeProc:
        pid = 4321

        def __init__(self, returncode):
            self.returncode = returncode

        def poll(self):
            return self.returncode

    def fake_popen(argv, **kwargs):
        proc = FakeProc(7 if not procs else None)
        procs.append(proc)
        return proc

    clock = {"now": 0.0}

    def fake_sleep(seconds):
        if seconds == 0.4:
            clock["now"] += preflight.GUI_WAIT_SECONDS + 1

    monkeypatch.setattr(preflight.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(preflight, "_window_pid_and_titles", lambda: (0, []))
    monkeypatch.setattr(preflight, "status", lambda root: {"running": False})
    monkeypatch.setattr(preflight, "_process_create_ts", lambda pid: 0)
    monkeypatch.setattr(preflight, "_stop_pids", lambda root, pids: 0)
    monkeypatch.setattr(preflight.time, "time", lambda: clock["now"])
    monkeypatch.setattr(preflight.time, "sleep", fake_sleep)

    result = preflight.start_gui(tmp_path, {"exe": sys.executable})

    assert len(procs) == 2
    assert "等待就绪超时" in result["message"]
    assert "退出码 7" not in result["message"]


def test_exit_diagnostic_reads_end_when_attempt_log_exceeds_read_cap(tmp_path):
    log = tmp_path / "pythonw_startup.log"
    log.write_bytes(("x" * 401_000 + "\nRuntimeError: last-line-marker\n").encode())

    message = preflight._exit_diagnostic(log, 0, 1)

    assert "last-line-marker" in message
    assert "退出码 1" in message


def test_startup_cli_args_maps_all_visible_choices():
    assert preflight.startup_cli_args({"startup_choice": "5"}) == ["--no-learning"]
    assert preflight.startup_cli_args({"startup_choice": "1"}) == ["--learning-minutes", "3"]
    assert preflight.startup_cli_args({"startup_choice": "3"}) == ["--learning-minutes", "15"]
    assert preflight.startup_cli_args({"startup_choice": "6"}) == ["--manual-learning"]
    assert preflight.startup_cli_args({}) == ["--no-learning"]


def test_learning_minutes_parser_handles_explicit_and_invalid_values():
    from core.startup_learning import learning_minutes_from_args

    assert learning_minutes_from_args(["--learning-minutes", "3"]) == 3
    assert learning_minutes_from_args(["--learning-minutes", "999"]) == 240
    assert learning_minutes_from_args(["--learning-minutes", "bad"]) == 0
    assert learning_minutes_from_args(["--manual-learning"]) == 0
    assert learning_minutes_from_args(["--no-learning"]) == 0


def test_deferred_startup_zero_budget_skips_first_run_learning():
    from core.startup_learning import run_deferred_startup

    class Learning:
        def __init__(self):
            self.initial_calls = 0

        def is_first_run_completed(self):
            return False

        def perform_initial_learning(self, **kwargs):
            self.initial_calls += 1
            return {"goals_total": 99}

    class Controller:
        def __init__(self):
            self.learning_engine = Learning()
            self.startup_calls = []

        def startup(self, *, learning_time_minutes):
            self.startup_calls.append(learning_time_minutes)
            return {}

    controller = Controller()
    result = run_deferred_startup(
        controller, learning_time=0, enable_downloads=False
    )

    assert result["success"] is True
    assert controller.startup_calls == [0]
    assert controller.learning_engine.initial_calls == 0


def test_launcher_passes_saved_skip_choice_to_start_gui(tmp_path, monkeypatch):
    import xiaoxi_launcher as launcher_ui

    profile = {"startup_choice": "5"}
    monkeypatch.setattr(
        launcher_ui.store, "reconcile_profile_provider", lambda root: profile
    )
    monkeypatch.setattr(launcher_ui.store, "resolve_provider", lambda root: "xiaoxi_api")
    captured = {}

    def fake_start_gui(root, py, **kwargs):
        captured.update(kwargs)
        return {"ok": True, "message": "started", "pid": 1, "retries": 1}

    class FakeTk:
        def after(self, _delay, callback):
            callback()

    monkeypatch.setattr(launcher_ui.preflight, "start_gui", fake_start_gui)
    app: Any = object.__new__(launcher_ui.LauncherApp)
    app.tk = FakeTk()
    app._set_footer = lambda *args: None
    app._start_ok = lambda result: captured.setdefault("ok", result)
    app.root_dir = tmp_path
    app.profile = {}
    app.py_info = {"exe": sys.executable}

    app._start_pipeline()

    assert captured["extra_args"] == ["--no-learning"]
