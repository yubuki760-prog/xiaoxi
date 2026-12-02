#!/usr/bin/env python3
"""改动对账器（compat_toolset 扩展 · 工具11）——无 git 环境的改动追踪。

病根面：本工程无版本控制，AI 会话改了哪些文件、哪些改了没验证，全靠交接
说明手写——漏写即黑箱。本工具用 sha256 快照对账：
  watch  = 扫描 core/ launcher/ tools/ tests/ test_50w/ + 关键根文件，
           落快照 test_output/change_ledger_snapshots/<时间戳>.json；
  diff   = 最新两份快照对账 → 改动/新增/删除清单 + 待验建议
           （自动映射：改动 core 文件 → tests_for_changes 最小测试集）；
  status = 当前树相对最新快照的未落盘改动。

用法：
    python tools/change_ledger.py watch                    # 开工前落基线快照
    python tools/change_ledger.py diff                     # 对账最近两快照
    python tools/change_ledger.py status                   # 当前树 vs 最新快照
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SNAP_DIR = PROJECT_ROOT / "test_output" / "change_ledger_snapshots"
WATCH_ROOTS = ["core", "launcher", "tools", "tests", "test_50w"]
WATCH_FILES = ["main.py", "xiaoxi_launcher.py", "register_engines.py",
               "requirements.txt", ".env", "config_defaults.json"]
CHUNK = 1 << 20


def _iter_watch_paths() -> list[Path]:
    paths: list[Path] = []
    for root in WATCH_ROOTS:
        d = PROJECT_ROOT / root
        if d.is_dir():
            paths.extend(sorted(p for p in d.rglob("*.py")
                                if "__pycache__" not in p.parts))
    for name in WATCH_FILES:
        p = PROJECT_ROOT / name
        if p.is_file():
            paths.append(p)
    return paths


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()[:16]


def _snapshot() -> dict:
    files = {}
    for p in _iter_watch_paths():
        rel = str(p.relative_to(PROJECT_ROOT)).replace("\\", "/")
        files[rel] = _digest(p)
    return {"taken_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "file_count": len(files), "files": files}


def _snapshots() -> list[Path]:
    if not SNAP_DIR.is_dir():
        return []
    return sorted(SNAP_DIR.glob("snapshot_*.json"))


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _print_diff(title: str, old: dict, new: dict) -> list[str]:
    of, nf = old.get("files", {}), new.get("files", {})
    changed = sorted(k for k in of.keys() & nf.keys() if of[k] != nf[k])
    added = sorted(nf.keys() - of.keys())
    removed = sorted(of.keys() - nf.keys())
    print(f"=== {title} ===")
    print(f"{old.get('taken_at', '?')} → {new.get('taken_at', '?')}")
    print(f"改动 {len(changed)} | 新增 {len(added)} | 删除 {len(removed)}")
    for label, items in (("改动", changed), ("新增", added), ("删除", removed)):
        for k in items:
            print(f"  [{label}] {k}")
    return changed


def _suggest_verify(changed: list[str]) -> None:
    core_changes = [c for c in changed if c.startswith("core/")]
    if not core_changes:
        return
    print("\n待验建议（工具4）：")
    print(f"  python tools/tests_for_changes.py {' '.join(core_changes)}")
    print("  交付底线：python tools/run_regression_gate.py")


def cmd_watch() -> int:
    snap = _snapshot()
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    base = time.strftime("%Y%m%d_%H%M%S")
    out = SNAP_DIR / f"snapshot_{base}.json"
    n = 1
    while out.exists():  # 同秒多次 watch 不覆盖：递增序号
        n += 1
        out = SNAP_DIR / f"snapshot_{base}_{n}.json"
    out.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    print(f"WATCH-OK {out.name}（{snap['file_count']} 文件）")
    print("会话开工基线已落盘；结束时再 watch 一次，用 diff 出改动对账")
    return 0


def cmd_diff() -> int:
    snaps = _snapshots()
    if len(snaps) < 2:
        print("FAIL 快照不足两份（<2）。先开工前 watch 一次、结束后再 watch 一次")
        return 1
    old, new = _load(snaps[-2]), _load(snaps[-1])
    changed = _print_diff(f"对账 {snaps[-2].name} ↔ {snaps[-1].name}", old, new)
    _suggest_verify(changed)
    print("LEDGER-DIFF-OK")
    return 0


def cmd_status() -> int:
    snaps = _snapshots()
    if not snaps:
        print("FAIL 无快照；先 python tools/change_ledger.py watch")
        return 1
    latest = _load(snaps[-1])
    cur = _snapshot()
    changed = _print_diff(f"未落盘改动 vs {snaps[-1].name}", latest, cur)
    print("LEDGER-STATUS-" + ("DIRTY" if changed else "CLEAN"))
    return 0


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            _s.reconfigure(errors="replace")
    cmd = argv[0] if argv else ""
    if cmd == "watch":
        return cmd_watch()
    if cmd == "diff":
        return cmd_diff()
    if cmd == "status":
        return cmd_status()
    print("用法: change_ledger.py watch | diff | status")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
