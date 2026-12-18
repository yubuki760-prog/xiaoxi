"""GI-20261217-014702-c94812 回归：GUI 单实例守卫（core/single_instance）。

覆盖：锁载荷与 launcher 格式兼容、他人存活拒绝、陈旧锁自清、pid 复用判定、
幂等重入、只删自己的锁、受控双进程争用只有单方获胜。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from core import single_instance as si

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCK_REL = Path("data") / "config" / "xiaoxi_app.lock"


def _read_lock(root: Path):
    return json.loads((root / LOCK_REL).read_text(encoding="utf-8"))


def _write_lock(root: Path, pid: int, created: float = 0.0, tag: str = "gui") -> None:
    p = root / LOCK_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pid": pid, "tag": tag, "created": created,
                             "time": time.strftime("%Y-%m-%d %H:%M:%S")},
                            ensure_ascii=False), encoding="utf-8")


def test_acquire_writes_launcher_compatible_payload(tmp_path):
    """获得锁后锁文件载荷与 launcher/preflight.py 写入格式兼容（pid/tag/created/time）。"""
    ok, msg = si.acquire_app_lock(tmp_path)
    try:
        assert ok, msg
        data = _read_lock(tmp_path)
        assert data["pid"] == os.getpid()
        assert data["tag"] == "gui"
        assert data["created"] > 0
        assert data["time"]
    finally:
        si.release_app_lock(tmp_path)


def test_rejected_when_other_instance_alive(tmp_path):
    """他人存活进程持锁（含 created 验明正身）→ 拒绝，锁不被破坏。"""
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        created = si._process_create_ts(proc.pid)
        _write_lock(tmp_path, proc.pid, created=created)
        ok, msg = si.acquire_app_lock(tmp_path)
        assert not ok
        assert str(proc.pid) in msg
        assert _read_lock(tmp_path)["pid"] == proc.pid
    finally:
        proc.kill()
        proc.wait(timeout=10)


def test_stale_lock_cleared_and_acquired(tmp_path):
    """陈旧锁（pid 已死）自动清除后可正常获取。"""
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait(timeout=30)
    _write_lock(tmp_path, p.pid, created=1.0)
    ok, msg = si.acquire_app_lock(tmp_path)
    try:
        assert ok, msg
        assert _read_lock(tmp_path)["pid"] == os.getpid()
    finally:
        si.release_app_lock(tmp_path)


def test_pid_reuse_created_mismatch_treated_stale(tmp_path):
    """锁内 pid 存活但 created 与真实创建时间不符（pid 被复用）→ 视为陈旧接管。"""
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        _write_lock(tmp_path, proc.pid, created=1.0)  # created 明显不符
        ok, msg = si.acquire_app_lock(tmp_path)
        assert ok, msg
        assert _read_lock(tmp_path)["pid"] == os.getpid()
    finally:
        si.release_app_lock(tmp_path)
        proc.kill()
        proc.wait(timeout=10)


def test_reacquire_same_pid_idempotent(tmp_path):
    """锁内 pid == 当前进程 → 视为已持有（启动器 spawn 后代写锁场景），幂等。"""
    _write_lock(tmp_path, os.getpid(), created=si._process_create_ts(os.getpid()))
    ok, msg = si.acquire_app_lock(tmp_path)
    assert ok, msg
    ok2, msg2 = si.acquire_app_lock(tmp_path)
    assert ok2, msg2
    si.release_app_lock(tmp_path)
    assert not (tmp_path / LOCK_REL).exists()


def test_release_only_removes_own_lock(tmp_path):
    """release 只删 pid == 自己的锁，不误删他人锁。"""
    _write_lock(tmp_path, 999999, created=1.0)  # 他人（死 pid）锁
    si.release_app_lock(tmp_path)
    assert (tmp_path / LOCK_REL).exists()
    ok, msg = si.acquire_app_lock(tmp_path)
    assert ok, msg
    si.release_app_lock(tmp_path)
    assert not (tmp_path / LOCK_REL).exists()


def test_real_second_process_refused(tmp_path):
    """受控双进程验证：进程 A 持锁期间，进程 B 获取必须被拒绝（GI 要求的真实争用验证）。"""
    hold_seconds = 20
    root_s = repr(str(tmp_path))
    marker_s = repr(str(tmp_path / "A_held.marker"))
    script_a = (
        "import time\n"
        "from core.single_instance import acquire_app_lock, release_app_lock\n"
        f"ok, msg = acquire_app_lock({root_s})\n"
        "print('WIN' if ok else 'LOSE:' + msg, flush=True)\n"
        "if ok:\n"
        f"    open({marker_s}, 'w', encoding='utf-8').write('held')\n"
        f"    time.sleep({hold_seconds})\n"
        f"    release_app_lock({root_s})\n"
    )
    script_b = (
        "from core.single_instance import acquire_app_lock, release_app_lock\n"
        f"ok, msg = acquire_app_lock({root_s})\n"
        "print('WIN' if ok else 'LOSE:' + msg, flush=True)\n"
        "if ok:\n"
        f"    release_app_lock({root_s})\n"
    )

    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
    proc_a = subprocess.Popen([sys.executable, "-c", script_a],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf-8", env=env)
    try:
        deadline = time.time() + 15
        while time.time() < deadline and not (tmp_path / "A_held.marker").exists():
            if proc_a.poll() is not None:
                break
            time.sleep(0.1)
        assert (tmp_path / "A_held.marker").exists(), \
            f"进程 A 未取得锁：{proc_a.stdout.read() if proc_a.poll() is not None else '超时'}"

        r_b = subprocess.run([sys.executable, "-c", script_b],
                             capture_output=True, text=True, encoding="utf-8",
                             env=env, timeout=30)
        out_b = (r_b.stdout or "") + (r_b.stderr or "")
        assert "LOSE" in out_b and "WIN" not in out_b, \
            f"进程 B 未被拒绝（A 持锁期间不应获胜）：{out_b}"
    finally:
        proc_a.kill()
        proc_a.wait(timeout=10)
