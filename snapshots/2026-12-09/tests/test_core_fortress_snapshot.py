"""CoreFortress.create_snapshot 并发撞名回归测试（2026-10-15）。

背景：快照目录名只精确到秒（`{tag}_%Y%m%d_%H%M%S`）且 exist_ok=True，
同秒两次创建写入同一目录；shutil.copy2 会把 core 只读属性带到快照文件，
后到者 open(dst,'wb') 撞只读文件 → PermissionError → 触发静默兜底红线。
"""

from __future__ import annotations

import os
import stat
from datetime import datetime
from pathlib import Path

from core.core_fortress import CoreFortress


class _FixedDateTime:
    """冻结 now()，让两次 create_snapshot 落在同一秒（复现撞名条件）。"""

    @classmethod
    def now(cls) -> datetime:
        return datetime(2026, 1, 1, 12, 0, 0)


def _make_fortress(tmp_path: Path, monkeypatch, *, readonly_src: bool) -> tuple[CoreFortress, Path]:
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    src = core_dir / "alpha.py"
    src.write_text("x = 1\n", encoding="utf-8")
    if readonly_src:
        os.chmod(src, stat.S_IREAD)
    monkeypatch.setattr(CoreFortress, "CRITICAL_CORE_FILES", ["alpha.py"])
    import core.core_fortress as cf

    monkeypatch.setattr(cf, "datetime", _FixedDateTime)
    fortress = CoreFortress(core_dir=str(core_dir), backup_dir=str(tmp_path / "bf"))
    return fortress, src


def test_startup_banner_is_silent_for_non_tty_stdout(tmp_path, monkeypatch, capsys):
    import core.core_fortress as cf

    fortress, _src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
    monkeypatch.setattr(cf.CoreFortress, "get_instance", classmethod(lambda cls: fortress))
    monkeypatch.setattr(fortress, "verify_integrity", lambda: type(
        "Report", (), {"threat_level": cf.ThreatLevel.SAFE, "total_files": 1,
                       "unchanged": 1, "modified": 0, "missing_files": [], "downgraded": 0},
    )())
    monkeypatch.setattr(fortress, "create_snapshot", lambda _tag: None)
    monkeypatch.setattr(fortress, "lock_core_files", lambda: None)
    monkeypatch.setattr(cf.sys.stdout, "isatty", lambda: False)

    cf.startup_protection_check()

    assert capsys.readouterr().out == ""


def test_accepted_state_and_export_core_modules_are_protected():
    required = {
        "chapter_generation_commit.py", "chapter_state_store.py",
        "chapter_lifecycle.py", "chapter_quality_gateway.py",
        "quality_dimension_registry.py", "book_final_audit.py",
        "book_export_service.py", "setting_reconciliation.py",
    }
    assert required.issubset(set(CoreFortress.CRITICAL_CORE_FILES))


class TestCreateSnapshotSameSecond:
    def test_same_second_creates_distinct_snapshot_dirs(self, tmp_path, monkeypatch):
        """同秒两次快照必须落到不同目录，且各自完整（目录名原子抢注）。"""
        fortress, src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
        try:
            dir1 = Path(fortress.create_snapshot("startup"))
            dir2 = Path(fortress.create_snapshot("startup"))
            assert dir1 != dir2
            assert (dir1 / "alpha.py").exists()
            assert (dir2 / "alpha.py").exists()
            assert (dir2 / "manifest.json").exists()
        finally:
            os.chmod(src, stat.S_IWRITE | stat.S_IREAD)

    def test_readonly_src_second_snapshot_no_permission_error(self, tmp_path, monkeypatch):
        """core 只读（copy2 带只读属性到快照）时，同秒第二次快照不得 PermissionError。"""
        fortress, src = _make_fortress(tmp_path, monkeypatch, readonly_src=True)
        try:
            dir1 = Path(fortress.create_snapshot("startup"))
            dir2 = Path(fortress.create_snapshot("startup"))
            assert dir1 != dir2
            assert (dir2 / "alpha.py").read_text(encoding="utf-8") == "x = 1\n"
        finally:
            os.chmod(src, stat.S_IWRITE | stat.S_IREAD)


def test_baseline_and_history_writes_are_atomic_and_valid_json(tmp_path, monkeypatch):
    fortress, _src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
    assert fortress.create_baseline(force=True) is True
    baseline = __import__("json").loads(fortress.baseline_file.read_text(encoding="utf-8"))
    assert baseline["file_count"] == 1
    assert "alpha.py" in baseline["fingerprints"]
    fortress._history = [{"event": "a"}]
    fortress._save_history()
    history = __import__("json").loads(fortress.history_file.read_text(encoding="utf-8"))
    assert history == [{"event": "a"}]
    assert not list(fortress.backup_dir.glob("*.tmp"))
