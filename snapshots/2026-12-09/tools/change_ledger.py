#!/usr/bin/env python3
"""改动对账器（compat_toolset 扩展 · 工具11）——无 git 环境的改动追踪。

watch 落全量基线；diff 默认仍比较最近两份快照。会话协调新增：
  snapshot --label <id>
  diff --since <本会话快照> [--paths ...] [--json]
  status --since <快照> [--paths ...]
--since 只使用调用方指定的本会话基线，不再把最近两份全局快照误算成本会话改动。
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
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


def _session_module():
    path = Path(__file__).resolve().parent / "change_ledger_session.py"
    spec = importlib.util.spec_from_file_location("_change_ledger_session", path)
    if spec is None or spec.loader is None:
        message = "change_ledger_session 加载失败"
        raise RuntimeError(message)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def _command_module():
    path = Path(__file__).resolve().parent / "change_ledger_commands.py"
    spec = importlib.util.spec_from_file_location("_change_ledger_commands", path)
    if spec is None or spec.loader is None:
        message = "change_ledger_commands 加载失败"
        raise RuntimeError(message)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

EXIT_BASELINE_MISSING = 5


def _root(root: Path | None) -> Path:
    return (root or PROJECT_ROOT).resolve()


def _snap_dir(root: Path | None, snap_dir: Path | None) -> Path:
    if snap_dir is not None:
        return snap_dir
    if root is None:
        return SNAP_DIR
    return _root(root) / "test_output" / "change_ledger_snapshots"


def _selected_watch_paths(base: Path, only_paths: list[str]) -> list[Path]:
    result: list[Path] = []
    for raw in only_paths:
        target = base / normalize_path(raw, base)
        if target.is_file():
            result.append(target)
        elif target.is_dir():
            result.extend(p for p in target.rglob("*")
                           if p.is_file() and "__pycache__" not in p.parts)
    return sorted(set(result))


def _iter_watch_paths(root: Path | None = None, only_paths: list[str] | None = None) -> list[Path]:
    base = _root(root)
    if only_paths:
        return _selected_watch_paths(base, only_paths)
    paths: list[Path] = []
    for name in WATCH_ROOTS:
        directory = base / name
        if directory.is_dir():
            paths.extend(p for p in directory.rglob("*.py") if "__pycache__" not in p.parts)
    paths.extend(base / name for name in WATCH_FILES if (base / name).is_file())
    return paths


def _digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(CHUNK):
            hasher.update(block)
    return hasher.hexdigest()[:16]


def _snapshot(root: Path | None = None, only_paths: list[str] | None = None) -> dict:
    base = _root(root)
    files = {}
    for path in _iter_watch_paths(base, only_paths):
        rel = str(path.relative_to(base)).replace("\\", "/")
        files[rel] = _digest(path)
    return {"taken_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "file_count": len(files), "files": files}


def _snapshots(snap_dir: Path | None = None) -> list[Path]:
    directory = snap_dir or SNAP_DIR
    return sorted(directory.glob("snapshot_*.json")) if directory.is_dir() else []


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_path(raw: str, root: Path | None = None) -> str:
    return _session_module().normalize_path(raw, _root(root))


def save_snapshot(label: str | None = None, root: Path | None = None,
                  snap_dir: Path | None = None) -> dict:
    base = _root(root)
    directory = _snap_dir(root, snap_dir)
    return _session_module().save_snapshot(
        root=base, snap_dir=directory, snapshot_factory=lambda: _snapshot(base), label=label)


def diff_since(base_ref: str, paths: list[str] | None = None,
               root: Path | None = None, snap_dir: Path | None = None) -> dict:
    base = _root(root)
    directory = _snap_dir(root, snap_dir)
    return _session_module().diff_since(
        base_ref, root=base, snap_dir=directory,
        snapshot_factory=lambda only: _snapshot(base, only), paths=paths)


def _print_result(title: str, result: dict) -> list[str]:
    print(f"=== {title} ===")
    print(f"{result['base_taken_at']} → {result['current_taken_at']}")
    print(f"改动 {len(result['changed'])} | 新增 {len(result['added'])} | 删除 {len(result['removed'])}")
    for label, items in (("改动", result["changed"]), ("新增", result["added"]),
                         ("删除", result["removed"])):
        for key in items:
            print(f"  [{label}] {key}")
    return result["changed"]


def _suggest_verify(changed: list[str]) -> None:
    core_changes = [item for item in changed if item.startswith("core/")]
    if not core_changes:
        return
    print("\n待验建议（工具4）：")
    print(f"  python tools/tests_for_changes.py {' '.join(core_changes)}")
    print("  交付底线：python tools/run_regression_gate.py")


def _context() -> dict:
    return {"save_snapshot": save_snapshot, "diff_since": diff_since,
            "print_result": _print_result, "suggest_verify": _suggest_verify,
            "snapshots": _snapshots, "load": _load, "snapshot": _snapshot}


def main(argv: list[str]) -> int:
    import contextlib
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")
    usage = "用法: change_ledger.py watch|snapshot|diff|status [--since ...] [--paths ...] [--json]"
    if "--help" in argv or "-h" in argv:
        print(usage)
        return 0
    command = argv[0] if argv else ""
    try:
        options = _command_module().parse_options(argv[1:])
    except ValueError as exc:
        print(f"FAIL {exc}")
        return 2
    commands = {"watch": "watch", "snapshot": "watch", "diff": "diff", "status": "status"}
    if command in commands:
        runner = getattr(_command_module(), f"run_cmd_{commands[command]}")
        return runner(options, _context())
    print("用法: change_ledger.py watch|snapshot|diff|status [--since ...] [--paths ...] [--json]")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
