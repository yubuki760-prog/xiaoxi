"""安装/升级/卸载的用户数据保护；仅使用标准库，供安装器与卸载器共享。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
import zipfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

MANIFEST_NAME = "backup_manifest.json"
PROTECTED_DIRECTORIES = (
    "novel_projects", "data", "knowledge_base", "exports", "reports", "world_states",
)
PROTECTED_FILES = (".env",)


class UserDataProtectionError(RuntimeError):
    """安装载荷或备份可能覆盖/删除用户数据。"""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_protected_relative(relative: str | Path, *, allow_external: bool = False) -> bool:
    path = PurePosixPath(str(relative).replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        message = f"非法路径：{relative}"
        raise UserDataProtectionError(message)
    if allow_external and len(path.parts) >= 3 and path.parts[0] == "_external" and path.parts[1].startswith("root_"):
        return True
    return bool(path.parts) and (
        path.parts[0] in PROTECTED_DIRECTORIES or path.name in PROTECTED_FILES
    )


def ensure_safe_payload_members(payload: str | Path) -> list[str]:
    """拒绝目录穿越和任何受保护用户数据，避免解压覆盖书稿/配置。"""
    names: list[str] = []
    with zipfile.ZipFile(payload, "r") as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if not name or name.endswith("/"):
                continue
            if is_protected_relative(name):
                message = f"安装包不得携带用户数据：{name}"
                raise UserDataProtectionError(message)
            names.append(name)
    return names


def _protected_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in PROTECTED_FILES:
        path = root / name
        if path.is_file():
            files.append(path)
    for name in PROTECTED_DIRECTORIES:
        directory = root / name
        if directory.is_dir():
            files.extend(path for path in directory.rglob("*") if path.is_file())
    return sorted(files, key=lambda item: str(item.relative_to(root)))


def external_project_roots(install_dir: str | Path) -> list[Path]:
    """只从安装目录 .env 读取书稿根；相对路径以安装目录为基准。"""
    base = Path(install_dir).expanduser().resolve()
    env_path = base / ".env"
    if not env_path.is_file():
        return []
    roots = []
    for raw_line in env_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() not in {"XIAOXI_NOVEL_PROJECTS_DIR", "XIAOXI_PROJECT_ROOT"}:
            continue
        value = value.strip().strip('"').strip("'")
        if value:
            root = Path(os.path.expandvars(value)).expanduser()
            if not root.is_absolute():
                root = base / root
            root = root.resolve()
            roots.append(root if key.strip() == "XIAOXI_NOVEL_PROJECTS_DIR" else root / "novel_projects")
    return list(dict.fromkeys(roots))


def _safe_external_root(root: Path, item: str | Path) -> Path | None:
    external_root = Path(item).expanduser().resolve()
    if not external_root.is_dir():
        return None
    if root.is_relative_to(external_root):
        message = f"外部书稿根包含程序目录，拒绝递归备份：{external_root}"
        raise UserDataProtectionError(message)
    try:
        relative_root = external_root.relative_to(root)
    except ValueError:
        relative_root = None
    if relative_root and relative_root.parts and relative_root.parts[0] in PROTECTED_DIRECTORIES:
        return None
    return external_root


def _external_backup_files(root: Path, extra_roots: Sequence[str | Path]) -> list[tuple[Path, str, str]]:
    files = []
    for index, item in enumerate(extra_roots, 1):
        external_root = _safe_external_root(root, item)
        if external_root is None:
            continue
        sources = sorted((path for path in external_root.rglob("*") if path.is_file()), key=lambda p: str(p))
        for source in sources:
            relative = source.relative_to(external_root).as_posix()
            files.append((source, f"_external/root_{index:02d}/{relative}", str(external_root)))
    return files


def _copy_into_staging(files: list[tuple[Path, str, str]], staging: Path) -> list[dict[str, Any]]:
    entries = []
    for source, relative, source_root in files:
        target = staging / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        entries.append({
            "relative_path": relative,
            "source_path": str(source) if source_root else "",
            "source_root": source_root,
            "sha256": _sha256(source),
            "size": source.stat().st_size,
        })
    return entries


def backup_user_data(
    install_dir: str | Path, *, reason: str, backup_root: str | Path | None = None,
    extra_roots: Sequence[str | Path] | None = None,
) -> dict[str, Any]:
    """复制受保护数据到程序目录外的带哈希快照；失败时中止安装/卸载。"""
    root = Path(install_dir).expanduser().resolve()
    files = [(path, path.relative_to(root).as_posix(), "") for path in _protected_files(root)] if root.is_dir() else []
    files.extend(_external_backup_files(root, extra_roots or []))
    parent = Path(backup_root).expanduser().resolve() if backup_root else root.parent / "XiaoxiAI_UserData_Backup"
    if not files:
        return {"version": 1, "reason": reason, "install_dir": str(root), "backup_dir": "", "files": []}
    parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    final = parent / f"{reason}_{stamp}_{os.getpid()}"
    staging = Path(tempfile.mkdtemp(prefix=f".{reason}_partial_", dir=parent))
    try:
        entries = _copy_into_staging(files, staging)
        manifest = {
            "version": 1,
            "reason": reason,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "install_dir": str(root),
            "backup_dir": str(final),
            "files": entries,
        }
        (staging / MANIFEST_NAME).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8",
        )
        if final.exists():
            message = f"备份目标已存在，拒绝覆盖：{final}"
            raise UserDataProtectionError(message)
        os.replace(staging, final)
        return manifest
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def restore_user_data(manifest: dict[str, Any], target_dir: str | Path) -> list[str]:
    """按清单校验并合并恢复；不删除目标目录中的额外书稿或报告。"""
    if manifest.get("version") != 1:
        message = "不支持的用户数据备份版本"
        raise UserDataProtectionError(message)
    backup = Path(str(manifest.get("backup_dir") or "")).resolve()
    target_root = Path(target_dir).expanduser().resolve()
    restored = []
    for item in manifest.get("files") or []:
        relative = str(item.get("relative_path") or "")
        if not is_protected_relative(relative, allow_external=True):
            message = f"备份包含非受保护路径：{relative}"
            raise UserDataProtectionError(message)
        source = backup / relative
        if not source.is_file() or _sha256(source) != item.get("sha256"):
            message = f"备份缺失或哈希不符：{relative}"
            raise UserDataProtectionError(message)
        destination = target_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".restore-tmp")
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
        if _sha256(destination) != item.get("sha256"):
            message = f"恢复后哈希不符：{relative}"
            raise UserDataProtectionError(message)
        restored.append(relative)
    return restored


def write_external_report(manifest: dict[str, Any], report_path: str | Path) -> None:
    """把备份位置写给安装器日志/报告；不包含书稿正文。"""
    path = Path(report_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
