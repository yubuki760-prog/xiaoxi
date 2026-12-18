"""作品目录迁移的同名冲突与内容保护契约。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "project_integrity_check.py"
spec = importlib.util.spec_from_file_location("project_migration_safety", TOOL)
checker = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(checker)


def test_move_dir_never_overwrites_different_content(tmp_path):
    src = tmp_path / "00_封面"
    dst = tmp_path / "07_素材" / "封面"
    src.mkdir()
    dst.mkdir(parents=True)
    (src / "cover.jpg").write_bytes(b"SOURCE-OLD")
    (dst / "cover.jpg").write_bytes(b"DEST-NEW")

    moved = []
    checker._move_dir(str(src), "07_素材/封面", str(tmp_path), moved)

    assert (dst / "cover.jpg").read_bytes() == b"DEST-NEW"
    rescued = list(dst.glob("cover.*.conflict.jpg"))
    assert len(rescued) == 1 and rescued[0].read_bytes() == b"SOURCE-OLD"
    assert not src.exists()
    assert moved[0]["conflicts"] == 1


def test_move_dir_deduplicates_identical_content(tmp_path):
    src = tmp_path / "revision_snapshots"
    dst = tmp_path / "system" / "backups" / "revision_snapshots"
    src.mkdir()
    dst.mkdir(parents=True)
    payload = b'{"same": true}'
    (src / "plan.json").write_bytes(payload)
    (dst / "plan.json").write_bytes(payload)

    moved = []
    checker._move_dir(str(src), "system/backups/revision_snapshots", str(tmp_path), moved)

    assert (dst / "plan.json").read_bytes() == payload
    duplicates = list(dst.glob("plan.*.duplicate.json"))
    assert len(duplicates) == 1 and duplicates[0].read_bytes() == payload
    assert not src.exists()
    assert moved[0]["duplicates"] == 1
    assert moved[0]["conflicts"] == 0


def test_move_dir_preserves_file_directory_type_conflict(tmp_path):
    src = tmp_path / "02_设定"
    dst = tmp_path / "03_设定"
    (src / "人物").mkdir(parents=True)
    dst.mkdir()
    (src / "人物" / "设定.json").write_text("{}", encoding="utf-8")
    (dst / "人物").write_text("not-a-directory", encoding="utf-8")

    moved = []
    checker._move_dir(str(src), "03_设定", str(tmp_path), moved)

    assert (dst / "人物").is_file()
    rescued = list(dst.glob("人物.*.conflict"))
    assert len(rescued) == 1 and rescued[0].is_dir()
    assert (rescued[0] / "设定.json").is_file()
    assert not src.exists()
    assert moved[0]["conflicts"] == 1


def test_corrupt_migration_log_is_backed_up(tmp_path):
    system = tmp_path / "system"
    system.mkdir()
    log = system / checker.MIGRATION_LOG
    log.write_text("{broken-history", encoding="utf-8")
    src = tmp_path / "revision_snapshots"
    src.mkdir()
    (src / "snapshot.json").write_text("{}", encoding="utf-8")

    result = checker.fix_project(str(tmp_path))

    assert result["moved"]
    corrupt = list(system.glob(f"{checker.MIGRATION_LOG}.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_text(encoding="utf-8") == "{broken-history"
    history = json.loads(log.read_text(encoding="utf-8"))
    assert history[-1]["from"] == "revision_snapshots"
