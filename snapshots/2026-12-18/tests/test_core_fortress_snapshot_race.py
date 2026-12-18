"""快照轮转并发删除的 TOCTOU 竞态回归（按职责从 test_core_fortress_snapshot 拆分）。"""
from __future__ import annotations

import pathlib

from core.core_fortress import CoreFortress


def test_list_snapshots_survives_entry_vanishing_midway(tmp_path, monkeypatch):
    """快照条目在 iterdir→stat 之间被并发轮转删除时不得崩溃（2026-12-17 总闸竞态）。

    复现窗口：victim 首次 stat（is_dir 判定）成功、随后 stat（排序取 mtime）
    抛 FileNotFoundError，精确模拟「列目录后条目被删」的 TOCTOU 竞态
    （GI-20261217-231625-2804a2：get_status_summary 撞 startup_ 快照轮转）。
    """
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    (core_dir / "alpha.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(CoreFortress, "CRITICAL_CORE_FILES", ["alpha.py"])
    fortress = CoreFortress(core_dir=str(core_dir), backup_dir=str(tmp_path / "bf"))
    snap_dir = tmp_path / "bf" / "snapshots"
    (snap_dir / "victim").mkdir(parents=True)
    (snap_dir / "survivor").mkdir(parents=True)

    orig_stat = pathlib.Path.stat
    calls: dict[str, int] = {}

    def _race_stat(self, *args, **kwargs):
        if self.name == "victim":
            calls["victim"] = calls.get("victim", 0) + 1
            if calls["victim"] >= 2:
                raise FileNotFoundError(2, "No such file or directory", str(self))
        return orig_stat(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "stat", _race_stat)

    names = [r.get("snapshot_name") for r in fortress.list_snapshots()]
    assert "victim" not in names, f"消失条目仍返回: {names}"
    assert "survivor" in names, f"存活条目丢失: {names}"

    latest = fortress.get_latest_snapshot()
    assert latest is not None and latest.endswith("survivor"), latest

    status = fortress.get_status_summary()
    assert status["snapshot_count"] == 1, status
