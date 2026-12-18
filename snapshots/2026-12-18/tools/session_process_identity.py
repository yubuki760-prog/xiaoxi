"""会话进程身份：区分短命 CLI、持久宿主与无法判定的旧 PID。"""
from __future__ import annotations

import os
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def process_started_at(pid: int) -> tuple[str, str]:
    """返回 (ISO 启动时间, 错误码)；无法可靠取得时为空/unknown。"""
    if pid <= 0:
        return "", "invalid_pid"
    if os.name == "nt":
        return _windows_started_at(pid)
    return _posix_started_at(pid)


def _windows_started_at(pid: int) -> tuple[str, str]:
    powershell = [
        "powershell", "-NoProfile", "-NonInteractive", "-Command",
        f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CreationDate.ToString('o')",
    ]
    try:
        result = subprocess.run(  # nosec B603 - 固定只读进程查询，PID 已校验为整数
            powershell, capture_output=True, text=True, timeout=5, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return "", "identity_unknown"
    value = (result.stdout or "").strip()
    if result.returncode != 0 or not value:
        return "", "process_not_found" if result.returncode == 0 else "identity_unknown"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC).isoformat(), ""
    except ValueError:
        return "", "identity_unknown"


def _posix_started_at(pid: int) -> tuple[str, str]:
    stat_path = Path(f"/proc/{pid}/stat")
    try:
        fields = stat_path.read_text(encoding="utf-8").split()
        start_ticks = int(fields[21])
        uptime = float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0])
        sysconf = getattr(os, "sysconf", None)
        hz = float(sysconf("SC_CLK_TCK")) if callable(sysconf) else 100.0
        started = datetime.now(UTC).timestamp() - uptime + start_ticks / hz
        return datetime.fromtimestamp(started, UTC).isoformat(), ""
    except (OSError, ValueError, IndexError):
        return "", "process_not_found" if not stat_path.exists() else "identity_unknown"


def current_host() -> str:
    return os.environ.get("COMPUTERNAME") or platform.node()


def identity_for_pid(pid: int, *, persistent_host: bool = True) -> dict[str, Any]:
    started, error = process_started_at(pid)
    return {
        "pid": pid,
        "pid_scope": "persistent_host" if persistent_host else "launcher_process",
        "process_started_at": started,
        "identity_error": error,
        "host": current_host(),
    }


def current_identity(*, persistent_host: bool = False) -> dict[str, Any]:
    return identity_for_pid(os.getpid(), persistent_host=persistent_host)


def _heartbeat_stale(session: dict[str, Any], now: datetime | None,
                     stale_seconds: int, pid: int) -> tuple[bool, dict[str, Any] | None]:
    raw = str(session.get("last_heartbeat_at") or "")
    try:
        heartbeat = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if heartbeat.tzinfo is None:
            heartbeat = heartbeat.replace(tzinfo=UTC)
        current = now or datetime.now(UTC)
        return (current - heartbeat.astimezone(UTC)).total_seconds() > stale_seconds, None
    except ValueError:
        return False, {"state": "identity_unknown", "recoverable": False,
                        "reason": "invalid heartbeat", "pid": pid}


def _live_identity(pid: int, expected: str) -> tuple[str, dict[str, Any] | None]:
    started, error = process_started_at(pid)
    if error == "process_not_found" and expected:
        return "", {"state": "process_dead", "recoverable": True,
                    "reason": "registered persistent host with start-time evidence is gone",
                    "pid": pid, "expected_started_at": expected}
    if error == "process_not_found":
        return "", {"state": "identity_unknown", "recoverable": False,
                    "reason": "PID not found but no registered start time; PID reuse/record age cannot be ruled out",
                    "pid": pid}
    if error or not started:
        return "", {"state": "identity_unknown", "recoverable": False,
                    "reason": error or "start time unavailable", "pid": pid}
    if expected and started != expected:
        return started, {
            "state": "pid_reused", "recoverable": False,
            "reason": "PID 存在但启动时间与登记不一致，禁止当作原会话处理",
            "pid": pid, "expected_started_at": expected, "actual_started_at": started,
        }
    return started, None


def _legacy_identity(identity: dict[str, Any], session: dict[str, Any]) -> tuple[int, str] | None:
    scope = identity.get("pid_scope") or session.get("pid_scope") or "legacy_unknown"
    pid = int(identity.get("pid") or session.get("pid") or 0)
    if scope == "persistent_host" and pid > 0:
        return None
    return pid, scope


def _active_result(pid: int, started: str, stale: bool) -> dict[str, Any]:
    return {
        "state": "heartbeat_stale_process_alive" if stale else "active",
        "recoverable": False,
        "reason": "process alive; requires explicit user override" if stale else "fresh",
        "pid": pid, "process_started_at": started,
    }


def _valid_pid(identity: dict[str, Any], session: dict[str, Any]) -> int | None:
    try:
        return int(identity.get("pid") or session.get("pid") or 0)
    except (TypeError, ValueError, OverflowError):
        return None


def classify(session: dict[str, Any], *, now: datetime | None = None,
             stale_seconds: int = 1800) -> dict[str, Any]:
    terminal = {"done", "stopped", "merged", "recovered"}
    if session.get("status") in terminal:
        return {"state": "terminal", "recoverable": False, "reason": "session terminal"}
    identity = session.get("process_identity")
    if not isinstance(identity, dict):
        identity = {}
    pid = _valid_pid(identity, session)
    if pid is None:
        return {"state": "identity_unknown", "recoverable": False,
                "reason": "invalid persisted pid", "pid": 0}
    legacy = _legacy_identity(identity, session)
    if legacy:
        pid, scope = legacy
        return {
            "state": "identity_unknown", "recoverable": False,
            "reason": "旧记录或 CLI PID 不能代表持久对话宿主；需用户终止授权或显式 host 身份",
            "pid": pid, "pid_scope": scope,
        }
    expected = str(identity.get("process_started_at") or session.get("process_started_at") or "")
    started, identity_error = _live_identity(pid, expected)
    if identity_error:
        return identity_error
    stale, invalid = _heartbeat_stale(session, now, stale_seconds, pid)
    if invalid:
        return invalid
    return _active_result(pid, started, stale)
