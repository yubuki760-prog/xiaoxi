"""会话哈希对账：改动归属、显式复核与审计；不合并或覆盖用户文本。"""
from __future__ import annotations

import contextlib
import json
import time
from typing import Any

from session_control_store import (
    EXIT_BASELINE_MISSING,
    EXIT_CLAIM_CONFLICT,
    ControlError,
    now_iso,
)


def claim_base_hash(store: Any, rel: str) -> tuple[Any, bool]:
    for claim_path in store.claims_dir.glob("*.json"):
        with contextlib.suppress(OSError, ValueError):
            old_claim = json.loads(claim_path.read_text(encoding="utf-8"))
            if old_claim.get("path", "").casefold() == rel.casefold() \
                    and "base_hash" in old_claim:
                return old_claim["base_hash"], True
    return None, False


def _missing_deleted(base: Any, current: Any, reviewed: Any, reviewed_present: bool,
                     claim_reviewed: Any) -> bool:
    known_previous = base if base is not None else claim_reviewed
    if reviewed_present and reviewed is not None:
        known_previous = reviewed
    return current is None and (known_previous is not None or reviewed_present)


def _confirmed_change(*, owner: str | None, rel: str, changed_files: list[str],
                      reviewed: Any, reviewed_present: bool,
                      claim_reviewed: Any, current: Any) -> bool:
    reviewed_match = reviewed_present and reviewed == current
    claim_match = claim_reviewed is not None and claim_reviewed == current
    recorded = not owner and rel in changed_files
    return reviewed_match or claim_match or recorded


def change_status(*, has_base: bool, base: Any, current: Any, owner: str | None,
                  session_id: str, rel: str, changed_files: list[str],
                  reviewed: Any = None, reviewed_present: bool = False,
                  claim_reviewed: Any = None) -> tuple[str, bool]:
    if not has_base:
        return "baseline_missing", False
    if _missing_deleted(base, current, reviewed, reviewed_present, claim_reviewed):
        return "missing_or_deleted", True
    if base == current:
        return "unchanged_by_anyone", False
    if owner and owner != session_id:
        return "changed_by_other_session", True
    if _confirmed_change(owner=owner, rel=rel, changed_files=changed_files,
                          reviewed=reviewed, reviewed_present=reviewed_present,
                          claim_reviewed=claim_reviewed, current=current):
        return "changed_by_this_session", False
    if owner == session_id:
        return "unreviewed_external_change", True
    return "changed_without_registered_writer", True


def change_type(base: Any, current: Any, has_base: bool) -> str:
    if base is None and current is not None and has_base:
        return "added"
    if current is None and base is not None:
        return "removed"
    return "modified"


def reconcile_path(store: Any, raw: str, session: dict[str, Any], old_files: dict[str, Any],
                   base_hashes: dict[str, Any], claims: list[dict[str, Any]]) -> tuple[str, dict[str, Any], bool, bool]:
    raw_path, _, section = raw.partition("#")
    rel = store.normalize_path(raw_path)
    current = store._hash_target(rel)
    has_base = rel in old_files or rel in base_hashes or store._watched_new_source(rel)
    base = old_files.get(rel, base_hashes.get(rel))
    if not has_base:
        base, has_base = claim_base_hash(store, rel)
    matching = [claim for claim in claims if store._claim_covers(claim, rel, section)]
    owner = next((claim["session_id"] for claim in matching), None)
    own_claim = next((claim for claim in matching
                      if claim["session_id"] == session["session_id"]), None)
    reviewed_hashes = session.get("reviewed_hashes", {})
    reviewed = reviewed_hashes.get(rel)
    status, blocking = change_status(
        has_base=has_base, base=base, current=current, owner=owner,
        session_id=session["session_id"], rel=rel,
        changed_files=session.get("changed_files", []),
        reviewed=reviewed, reviewed_present=rel in reviewed_hashes,
        claim_reviewed=(own_claim or {}).get("reviewed_hash"))
    info = {"status": status, "path": rel, "section": section,
            "base_hash": base, "current_hash": current,
            "change_type": change_type(base, current, has_base),
            "claim_owner": owner, "reviewed": status == "reconciled",
            "blocking": blocking, "mtime": store._mtime(rel)}
    return raw, info, blocking, not has_base


def _review_one(store: Any, session_id: str, info: dict[str, Any],
                claims: list[dict[str, Any]], timestamp: str) -> str:
    rel, current, previous = info["path"], info["current_hash"], info["status"]
    unreviewable = {"missing_or_deleted", "baseline_missing", "changed_by_other_session"}
    if info.get("claim_owner") not in {None, session_id} or previous in unreviewable:
        return "skipped"
    own_path_claims = []
    for claim in claims:
        if claim["session_id"] != session_id or claim["path"].casefold() != rel.casefold():
            continue
        own_path_claims.append(claim)
        if store._claim_covers(claim, rel, info.get("section", "")):
            claim["reviewed_hash"] = current
            claim["reviewed_at"] = timestamp
            store._write_json(store._claim_path(claim["path"], claim.get("section", "")), claim)
    if not own_path_claims:
        return "unowned"
    info.update(status="reconciled", blocking=False, reviewed=True)
    store._append_event(store.events_path, {
        "at": timestamp, "event": "hash_reviewed", "session_id": session_id,
        "path": rel, "section": info.get("section", ""),
        "previous_status": previous, "reviewed_hash": current,
    })
    return "claimed"


def review_hashes(store: Any, session: dict[str, Any], report: dict[str, Any],
                  claims: list[dict[str, Any]]) -> None:
    session_id = session["session_id"]
    reviewed_hashes = dict(session.get("reviewed_hashes", {}))
    timestamp = now_iso()
    for info in report.values():
        if _review_one(store, session_id, info, claims, timestamp) == "unowned":
            reviewed_hashes[info["path"]] = info["current_hash"]
            info.update(status="reconciled", blocking=False, reviewed=True)
    session["reviewed_hashes"] = reviewed_hashes
    store._save_session(session)


def _requested_paths(session: dict[str, Any], paths: list[str] | None) -> list[str]:
    return (paths or list(session.get("claimed_targets", []))
            or list(session.get("base_hashes", {}).keys())
            or list(session.get("changed_files", [])))


def reconcile(store: Any, session_id: str, paths: list[str] | None = None,
              review: bool = False) -> dict[str, Any]:
    started = time.perf_counter()
    with store._global_lock():
        session = store._read_session(session_id)
        snapshot = store._resolve_snapshot(session.get("base_snapshot", ""))
        old_files = snapshot.get("files", {})
        base_hashes = session.get("base_hashes", {})
        claims = store.active_claims()
        requested = _requested_paths(session, paths)
        if not requested:
            return {"session_id": session_id, "paths": {}, "scanned_files": 0,
                    "llm_called": False,
                    "next_action": "无关注路径；只在 claimed/changed paths 上对账"}
        report: dict[str, Any] = {}
        blocking = False
        baseline_missing = False
        for raw in sorted(set(requested)):
            key, info, path_blocking, path_missing = reconcile_path(
                store, raw, session, old_files, base_hashes, claims)
            report[key] = info
            blocking = blocking or path_blocking
            baseline_missing = baseline_missing or path_missing
        if review and not baseline_missing:
            review_hashes(store, session, report, claims)
            blocking = any(item.get("blocking") for item in report.values())
        result = {"session_id": session_id, "base_snapshot": session.get("base_snapshot"),
                  "generated_at": now_iso(), "paths": report,
                  "scanned_files": len(report), "llm_called": False,
                  "review_hashes": review,
                  "elapsed_ms": round((time.perf_counter() - started) * 1000, 2)}
        output = store.reconciliation_dir / f"{session_id}_{time.strftime('%Y%m%d_%H%M%S')}.json"
        store._write_json(output, result)
        result["report_path"] = store._home_relative(output)
    store._metric("reconcile", session_id, started, scanned=len(report))
    if baseline_missing:
        message = "部分路径无基线，不能判断改动归属"
        raise ControlError(message, EXIT_BASELINE_MISSING, result)
    if blocking:
        msg = "检测到未复核改动、他人改动、claim 冲突或文件缺失；停止覆盖并重读"
        raise ControlError(msg, EXIT_CLAIM_CONFLICT, result)
    return result
