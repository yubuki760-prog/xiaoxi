#!/usr/bin/env python3
"""长篇状态审计对账检查：accepted/projection/04镜像 hash 与批注六件套。

只读：只解析工程内已有文件并返回错误清单，不修改工程内容；
唯一例外是把审计链违约产生的 ``*.quarantine.*`` 改名还原回原件
（还原 = 工程保持调用前原状，符合 long_form_state_audit 的只读契约）。
供 tools/long_form_state_audit 的 scan_project_state / build_report 复用。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

CHAPTER_DIR_RE = re.compile(r"第(\d+)章")
MANUSCRIPT_RE = re.compile(r"第(\d+)章\.md$")
ACCEPTED_STATUSES = {"accepted_ai", "accepted_user"}
# 与 core/chapter_acceptance_receipt.REQUIRED_ARTIFACTS、core/project_layout 保持一致
REQUIRED_ACCEPTANCE_ARTIFACTS = ("前情叙述.txt", "批注笔记.md")
QUARANTINE_MARK = ".quarantine."


def _body_candidates(chapter_dir: Path, number: int) -> list[Path]:
    """与 project_layout.chapter_body_candidates 的三个既有权威名保持一致。"""
    return [
        chapter_dir / "正文.md",
        chapter_dir / f"第{number:03d}章.txt",
        chapter_dir / f"第{number}章.txt",
    ]


def text_sha256(path: Path) -> str | None:
    """与 core.ai_controller_runtime_mixin 的 accepted_hash 口径一致（utf-8-sig 文本 hash）。"""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _mirror_map(root: Path) -> dict[int, Path]:
    mirrors: dict[int, Path] = {}
    mirror_root = root / "04_正文"
    if not mirror_root.is_dir():
        return mirrors
    for path in sorted(mirror_root.glob("第*章.md")):
        match = MANUSCRIPT_RE.fullmatch(path.name)
        if match and path.is_file():
            mirrors[int(match.group(1))] = path
    return mirrors


def _accepted_body_error(
    root: Path, chapter_dir: Path, number: int, accepted: str
) -> dict[str, Any] | None:
    body = next(
        (item for item in _body_candidates(chapter_dir, number) if item.is_file()), None
    )
    if body is None:
        return None
    actual = text_sha256(body)
    if actual is None or actual == accepted:
        return None
    return {
        "code": "accepted_hash_mismatch", "chapter": number,
        "path": _rel(root, body), "expected": accepted, "actual": actual,
    }


def _mirror_error(
    root: Path, number: int, accepted: str, mirrors: dict[int, Path]
) -> dict[str, Any] | None:
    mirror = mirrors.get(number)
    if mirror is None:
        return None
    mirror_hash = text_sha256(mirror)
    if mirror_hash is None or mirror_hash == accepted:
        return None
    return {
        "code": "manuscript_projection_mismatch", "chapter": number,
        "path": _rel(root, mirror), "expected": accepted, "actual": mirror_hash,
    }


def _projection_error(
    root: Path, state_path: Path, number: int, accepted: str, data: dict[str, Any]
) -> dict[str, Any] | None:
    projection = str(data.get("projection_hash") or "")
    projection_status = str(data.get("projection_status") or "")
    if not (projection and projection_status == "current" and projection != accepted):
        return None
    return {
        "code": "projection_hash_mismatch", "chapter": number,
        "path": _rel(root, state_path),
        "expected": accepted, "actual": projection,
    }


def _accepted_hash_errors(
    root: Path,
    chapter_dir: Path,
    state_path: Path,
    number: int,
    data: dict[str, Any],
    mirrors: dict[int, Path],
) -> list[dict[str, Any]]:
    accepted = str(data.get("accepted_hash") or "")
    checks = (
        _accepted_body_error(root, chapter_dir, number, accepted),
        _mirror_error(root, number, accepted, mirrors),
        _projection_error(root, state_path, number, accepted, data),
    )
    return [error for error in checks if error is not None]


def _artifact_errors(
    root: Path, chapter_dir: Path, number: int | None
) -> list[dict[str, Any]]:
    return [
        {
            "code": "missing_acceptance_artifact", "chapter": number,
            "path": _rel(root, chapter_dir / artifact), "artifact": artifact,
        }
        for artifact in REQUIRED_ACCEPTANCE_ARTIFACTS
        if not (chapter_dir / artifact).is_file()
    ]


def _reconcile_one(
    root: Path,
    chapter_dir: Path,
    state_path: Path,
    number: int | None,
    data: dict[str, Any],
    mirrors: dict[int, Path],
) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    accepted = str(data.get("accepted_hash") or "")
    source_status = str(data.get("source_status") or "")
    accepted_chapter = source_status in ACCEPTED_STATUSES or bool(accepted)

    if accepted and accepted_chapter and number is not None:
        errors.extend(
            _accepted_hash_errors(root, chapter_dir, state_path, number, data, mirrors)
        )
    if accepted_chapter and chapter_dir.is_dir():
        errors.extend(_artifact_errors(root, chapter_dir, number))
    return errors


def reconcile_chapter_states(root: Path) -> list[dict[str, Any]]:
    """对账 accepted_hash/projection_hash/04镜像 hash 与批注六件套；只报告不修改。"""
    errors: list[dict[str, Any]] = []
    chapters_root = root / "02_章节"
    if not chapters_root.is_dir():
        return errors
    mirrors = _mirror_map(root)
    for state_path in sorted(chapters_root.glob("第*章/system/state.json")):
        chapter_dir = state_path.parent.parent
        match = CHAPTER_DIR_RE.fullmatch(chapter_dir.name)
        number = int(match.group(1)) if match else None
        try:
            data = json.loads(state_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue  # 解析失败已由 _check_json_file 记录 invalid_json/unreadable_json
        if not isinstance(data, dict):
            continue
        errors.extend(_reconcile_one(root, chapter_dir, state_path, number, data, mirrors))
    return errors


def snapshot_project_files(root: Path) -> set[str]:
    """工程内全部文件的相对路径集合（名字级快照，用于检测审计链的写副作用）。"""
    if not root.is_dir():
        return set()
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    }


def restore_audit_side_effects(root: Path, before: set[str]) -> list[dict[str, Any]]:
    """审计链违约改工程：quarantine 改名还原回原件；其余增删只报告不动。"""
    errors: list[dict[str, Any]] = []
    after = snapshot_project_files(root)
    added, removed = after - before, before - after
    restored: set[str] = set()
    for item in sorted(added):
        if QUARANTINE_MARK not in item:
            errors.append({"code": "audit_added_project_file", "path": item, "restored": False})
            continue
        original = item.split(QUARANTINE_MARK, 1)[0]
        if original in removed:
            try:
                (root / item).replace(root / original)
            except OSError as exc:
                errors.append({
                    "code": "audit_quarantine_side_effect", "path": original,
                    "quarantine": item, "restored": False, "error": str(exc),
                })
            else:
                restored.add(original)
                errors.append({
                    "code": "audit_quarantine_side_effect", "path": original,
                    "quarantine": item, "restored": True,
                })
        else:
            errors.append({
                "code": "audit_quarantine_side_effect", "path": original,
                "quarantine": item, "restored": False,
                "error": "原件未消失或不在快照内，仅报告不改动",
            })
    errors.extend(
        {"code": "audit_removed_project_file", "path": item, "restored": False}
        for item in sorted(removed - restored)
    )
    return errors
