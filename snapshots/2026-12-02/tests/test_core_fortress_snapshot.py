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
