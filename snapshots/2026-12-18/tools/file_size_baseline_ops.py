"""文件体积基线的合并、rename 血缘、路径规范化与定向分片更新。"""
from __future__ import annotations

import argparse
import posixpath
from pathlib import Path, PureWindowsPath
from typing import Any


def make_baseline(files: dict[str, Path]) -> dict[str, Any]:
    from file_size_guard import file_hash, line_count

    return {
        "schema_version": 1,
        "description": "文件体积棘轮：禁止存量大文件增长；更新须由显式 --update-baseline 完成。",
        "files": {
            rel: {"lines": line_count(path), "sha256": file_hash(path)}
            for rel, path in files.items()
        },
    }


def merged_entry(rel: str, entry: dict[str, Any], old: dict[str, Any] | None,
                 max_new_lines: int, exemptions: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], bool]:
    lines = int(entry["lines"])
    old_lines = int(old.get("lines", 0)) if old is not None else 0
    preserved = old is not None and lines > old_lines
    merged = {"lines": old_lines, "sha256": entry["sha256"]} if preserved else dict(entry)
    exempt_new = lines > max_new_lines and (
        bool(old and old.get("exempt_new")) or (old is None and rel in exemptions)
    )
    if exempt_new:
        merged["exempt_new"] = True
    return merged, preserved


def normalize_project_path(raw: str, known: set[str] | None = None) -> str:
    text = str(raw).strip().replace("\\", "/")
    if not text or Path(text).is_absolute() or PureWindowsPath(str(raw)).drive:
        msg = f"路径必须是项目相对路径，禁止绝对路径: {raw}"
        raise ValueError(msg)
    normalized = posixpath.normpath(text)
    if normalized in {"", ".", ".."} or normalized.startswith("../"):
        msg = f"路径逃逸项目根: {raw}"
        raise ValueError(msg)
    if known is not None:
        by_fold = {name.casefold(): name for name in known}
        actual = by_fold.get(normalized.casefold())
        if actual is None:
            msg = f"路径不在当前源码/基线集合中，拒绝定向写入: {raw}"
            raise ValueError(msg)
        return actual
    return normalized


def normalize_selected_paths(raw_paths: list[str], known: set[str]) -> set[str]:
    return {normalize_project_path(item, known) for item in raw_paths}


def rename_sources(renames: dict[str, str] | None, old_files: dict[str, Any],
                   fresh_files: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    used: set[str] = set()
    for new_raw, old_raw in (renames or {}).items():
        new = normalize_project_path(new_raw, set(fresh_files))
        old = normalize_project_path(old_raw, set(old_files))
        if new in result:
            msg = f"rename 新路径规范化后重复: {new}"
            raise ValueError(msg)
        if old in used or old == new or old not in old_files:
            msg = f"rename 映射无效或旧路径重复: {new}={old}"
            raise ValueError(msg)
        if old in fresh_files:
            msg = f"rename 旧路径必须已消失，禁止复制后借旧零点: {old}"
            raise ValueError(msg)
        if new in old_files:
            msg = f"rename 新路径已登记，禁止覆盖既有路径血缘: {new}"
            raise ValueError(msg)
        used.add(old)
        result[new] = old
    return result


def _old_by_hash(old_files: dict[str, Any], fresh_files: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for old, entry in old_files.items():
        if old not in fresh_files:
            result.setdefault(str(entry.get("sha256", "")), set()).add(old)
    return result


def _undeclared_move(new: str, entry: dict[str, Any], old_files: dict[str, Any],
                     candidates: set[str], growth_limit: int) -> str | None:
    old_lines = max((int(old_files[item].get("lines", 0)) for item in candidates), default=0)
    if candidates and int(entry["lines"]) > old_lines + growth_limit:
        return f"{new} <- {sorted(candidates)}"
    return None


def require_declared_renames(old_files: dict[str, Any], fresh_files: dict[str, Any],
                             sources: dict[str, str], max_new_lines: int) -> None:
    growth_limit = min(100, max_new_lines)
    old_by_hash = _old_by_hash(old_files, fresh_files)
    undeclared = []
    for new, entry in fresh_files.items():
        if new in old_files or new in sources or not entry.get("sha256"):
            continue
        candidates = old_by_hash.get(str(entry["sha256"]), set())
        move = _undeclared_move(new, entry, old_files, candidates, growth_limit)
        if move:
            undeclared.append(move)
    if undeclared:
        msg = ("检测到疑似搬家/复制但未显式声明；禁止借新路径重置行数零点。"
               "请使用 --rename 新路径=旧路径: " + "; ".join(undeclared))
        raise ValueError(msg)


def merge_baseline(
    old_baseline: dict[str, Any], files: dict[str, Path], max_new_lines: int = 1200,
    exemptions: dict[str, dict[str, Any]] | None = None,
    renames: dict[str, str] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """新增/缩小可登记；搬家须显式映射，旧文件行数零点只降不升。"""
    old_files = old_baseline.get("files", {})
    fresh_files = make_baseline(files)["files"]
    exemptions = exemptions or {}
    sources = rename_sources(renames, old_files, fresh_files)
    require_declared_renames(old_files, fresh_files, sources, max_new_lines)
    merged_files: dict[str, Any] = {}
    preserved_growth: list[str] = []
    for rel, entry in fresh_files.items():
        old_name = sources.get(rel, rel)
        merged, preserved = merged_entry(
            rel, entry, old_files.get(old_name), max_new_lines, exemptions)
        if rel in sources:
            merged["renamed_from"] = old_name
        merged_files[rel] = merged
        if preserved:
            preserved_growth.append(rel)
    baseline = {
        "schema_version": 1,
        "description": "文件体积棘轮：旧文件行数零点只降不升；更新须显式执行并通过增长校验。",
        "files": dict(sorted(merged_files.items())),
    }
    return baseline, preserved_growth


def parse_renames(raw_renames: list[str]) -> dict[str, str]:
    result = {}
    for item in raw_renames:
        new, separator, old = item.partition("=")
        if not separator or not new.strip() or not old.strip():
            msg = f"--rename 必须为 新路径=旧路径: {item}"
            raise ValueError(msg)
        if new in result:
            msg = f"--rename 新路径重复: {new}"
            raise ValueError(msg)
        result[new] = old
    return result


def selected_changes(selected: set[str], updated_files: dict[str, Any],
                     remove: set[str]) -> dict[str, Any]:
    changes = {name: updated_files.get(name) for name in selected}
    for old in remove:
        if old not in updated_files:
            changes[old] = None
    return changes


def _selected_remove(args: argparse.Namespace, renames: dict[str, str], selected: set[str],
                     files: dict[str, Path], old_files: dict[str, Any]) -> set[str]:
    rename_old = {normalize_project_path(old, set(old_files))
                  for new, old in renames.items()
                  if normalize_project_path(new, set(files)) in selected}
    remove = set(getattr(args, "remove", []) or []) | rename_old
    return {normalize_project_path(item, set(old_files)) for item in remove}


def _update_sharded(args: argparse.Namespace, baseline_dir: Path, selected: set[str],
                    renames: dict[str, str], files: dict[str, Path],
                    old_files: dict[str, Any], updated: dict[str, Any]) -> None:
    from baseline_shard_store import update_shards

    remove = _selected_remove(args, renames, selected, files, old_files)
    changes = selected_changes(selected, updated["files"], remove)
    update_shards(baseline_dir, changes, kind="file_size",
                  lock_root=Path(args.root).resolve())


def update_selected_or_full(args: argparse.Namespace, baseline_path: Path,
                            baseline_dir: Path, baseline: dict[str, Any],
                            files: dict[str, Path], settings: Any,
                            exemptions: dict[str, dict[str, Any]],
                            old_files: dict[str, Any]) -> tuple[int, int]:
    renames = parse_renames(getattr(args, "rename", []) or [])
    updated, preserved = merge_baseline(
        baseline, files, settings.max_new_lines, exemptions, renames)
    selected_raw = getattr(args, "paths", None) or []
    known = set(files) | set(old_files)
    selected = normalize_selected_paths(selected_raw, known) if selected_raw else set()
    if selected and not baseline_dir.exists():
        msg = "--paths 定向更新需要已迁移的分片基线目录"
        raise ValueError(msg)
    if selected and baseline_dir.exists():
        _update_sharded(args, baseline_dir, selected, renames, files, old_files, updated)
    elif getattr(args, "remove", None):
        msg = "--remove 仅支持与 --paths 和分片目录一起使用"
        raise ValueError(msg)
    else:
        from file_size_guard import write_baseline

        write_baseline(args, baseline_path, updated)
    return len(updated["files"]), len(preserved)
