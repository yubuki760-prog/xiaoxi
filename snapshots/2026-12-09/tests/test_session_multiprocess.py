"""真实多进程：区域互斥、不同区域并行、原子状态和全局优先级。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".runtime" / "python311_full" / "python.exe"
if not PYTHON.exists():
    PYTHON = Path(sys.executable)


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "core" / "sample.py").write_text(
        "def alpha():\n    return 1\n\ndef beta():\n    return 2\n", encoding="utf-8",
    )
    return root


def _env(home: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["XIAOXI_SESSION_CONTROL_HOME"] = str(home)
    env["PYTHONPATH"] = str(ROOT / "tools")
    return env


def _cli(home: Path, project: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(PYTHON), str(ROOT / "tools" / "sessionctl.py"), "--project-root", str(project), *args],
        env=_env(home), capture_output=True, text=True, timeout=30, check=False,
    )


def _start(home, project, sid):
    result = _cli(home, project, "start", "--task", "mp", "--session-id", sid, "--next", "test")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("same", [True, False])
def test_multiprocess_region_claims_exactly_one_for_same_and_both_for_disjoint(tmp_path, same):
    project = _project(tmp_path)
    home = tmp_path / "control"
    _start(home, project, "a")
    _start(home, project, "b")
    section_a = "alpha"
    section_b = "alpha" if same else "beta"
    args_a = ("claim", "--session", "a", "--path", "core/sample.py", "--mode", "code_region", "--section", section_a)
    args_b = ("claim", "--session", "b", "--path", "core/sample.py", "--mode", "code_region", "--section", section_b)
    with __import__("concurrent.futures").futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda args: _cli(home, project, *args), [args_a, args_b]))
    codes = sorted(result.returncode for result in results)
    assert codes == ([0, 3] if same else [0, 0]), [(r.stdout, r.stderr) for r in results]
    status = _cli(home, project, "status", "--json")
    payload = json.loads(status.stdout)
    assert len(payload["claims"]) == (1 if same else 2)


def test_global_priority_blocks_real_cli_other_task_and_close_restores(tmp_path):
    project = _project(tmp_path)
    home = tmp_path / "control"
    _start(home, project, "owner")
    _start(home, project, "other")
    decision = _cli(
        home, project, "decide", "--task", "governance", "--summary", "global",
        "--scope", "global", "--priority", "critical", "--owner-session", "owner",
    )
    assert decision.returncode == 0, decision.stderr
    decision_id = decision.stdout.split("DECISION-OK ")[1].split()[0]
    blocked = _cli(home, project, "claim", "--session", "other", "--path", "core/sample.py")
    assert blocked.returncode == 8
    assert "GLOBAL-PRIORITY-ACTIVE" in blocked.stderr
    closed = _cli(home, project, "close-decision", "--decision", decision_id, "--actor", "user")
    assert closed.returncode == 0, closed.stderr
    allowed = _cli(home, project, "claim", "--session", "other", "--path", "core/sample.py")
    assert allowed.returncode == 0, allowed.stderr
