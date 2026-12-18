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

import core.core_fortress as cf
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


def test_dangerous_drift_never_auto_restores_parallel_source(tmp_path, monkeypatch):
    """旧基线的缩小/减方法不等于篡改；启动只能告警，禁止覆盖当前源码。"""
    fortress, src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
    src.write_text("x = 0  # 旧快照\n", encoding="utf-8")
    fortress.create_snapshot("old")
    original = "x = 1  # 并行会话的合法重构\n"
    src.write_text(original, encoding="utf-8")
    report = type("Report", (), {
        "threat_level": cf.ThreatLevel.DANGEROUS,
        "total_files": 1, "unchanged": 0, "modified": 1,
        "missing_files": [], "downgraded": 1,
        "downgraded_files": ["alpha.py"],
        "action_taken": "",
    })()
    monkeypatch.setattr(cf.CoreFortress, "get_instance", classmethod(lambda cls: fortress))
    monkeypatch.setattr(fortress, "verify_integrity", lambda: report)
    monkeypatch.setattr(fortress, "create_snapshot", lambda _tag: None)
    lock_calls = []
    monkeypatch.setattr(fortress, "lock_core_files", lambda: lock_calls.append(1))

    assert fortress.auto_heal(report) is False
    cf.startup_protection_check()

    assert src.read_text(encoding="utf-8") == original
    assert report.action_taken == "review_required_no_auto_restore"
    assert lock_calls == [], "漂移待复核时不得批量设只读，阻碍其他会话合法修复"
    assert not list((tmp_path / "bf" / "corrupted").glob("*"))


def test_baseline_and_history_writes_are_atomic_and_valid_json(tmp_path, monkeypatch):
    fortress, _src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
    assert fortress.create_baseline(force=True) is True
    baseline = __import__("json").loads(fortress.baseline_file.read_text(encoding="utf-8"))
    assert baseline["file_count"] == 1
    assert "alpha.py" in baseline["fingerprints"]
    events = [h.get("event") for h in fortress._history]
    assert events.count("baseline_created") == 1, f"基线创建必须写 protection_history 留痕: {events}"
    fortress._history = fortress._history + [{"event": "a"}]
    fortress._save_history()
    history = __import__("json").loads(fortress.history_file.read_text(encoding="utf-8"))
    assert history[-1] == {"event": "a"}
    assert [h.get("event") for h in history].count("baseline_created") == 1
    assert not list(fortress.backup_dir.glob("*.tmp"))


def test_baseline_creation_leaves_audit_trail_in_history(tmp_path, monkeypatch):
    """基线创建/重建必须写 protection_history 留痕（2026-12-17 00:47 静默重建成谜教训）。

    旧缺陷：create_baseline 只写基线文件不写历史，基线丢失后的兜底重建
    （verify_integrity / ai_controller 启动路径）会静默吞掉此前全部漂移且无痕可查。
    """
    import json

    fortress, _src = _make_fortress(tmp_path, monkeypatch, readonly_src=False)
    assert fortress.create_baseline() is True
    history = json.loads(fortress.history_file.read_text(encoding="utf-8"))
    events = [h.get("event") for h in history]
    assert events.count("baseline_created") == 1, f"首次创建未留痕: {events}"

    # 基线已存在时的跳过创建不得重复留痕
    assert fortress.create_baseline() is True
    history = json.loads(fortress.history_file.read_text(encoding="utf-8"))
    assert [h.get("event") for h in history].count("baseline_created") == 1

    # force=True 重建同样必须留痕（forced 标记）
    assert fortress.create_baseline(force=True) is True
    history = json.loads(fortress.history_file.read_text(encoding="utf-8"))
    assert [h.get("event") for h in history].count("baseline_created") == 2
    assert history[-1].get("forced") is True
