"""test_50w/test_core_fortress.py 验证脚本不得对生产单例做写操作（force 基线/快照/锁核）。"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "test_50w" / "test_core_fortress.py"
BASELINE = ROOT / "backup_files" / "core_fortress" / "integrity_baseline.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_script_has_no_forced_production_writes():
    """脚本源码不得对生产单例 fortress 调用任何写操作（GI-20261217-192422）。"""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "fortress.create_baseline(force=True)" not in source
    assert "fortress.create_snapshot" not in source
    assert "fortress.lock_core_files" not in source


def test_script_run_preserves_production_baseline():
    """脚本运行后生产完整性基线 hash 必须保持不变，运行即吞漂移=违规。"""
    before = _sha256(BASELINE)
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, timeout=300, cwd=str(ROOT),
    )
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
    assert _sha256(BASELINE) == before, "运行脚本后生产完整性基线被改写（吞漂移）"
