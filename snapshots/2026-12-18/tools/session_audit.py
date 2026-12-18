"""会话审计与 doctor 查询；不自动修复业务文件。"""
from __future__ import annotations

import json
from typing import Any


def _session_matches(item: dict[str, Any], task: str | None, session_id: str | None) -> bool:
    return (not task or item.get("task_id") == task) \
        and (not session_id or item["session_id"] == session_id)


def _override_matches(item: dict[str, Any], session_id: str | None) -> bool:
    return not session_id or item.get("old_session") == session_id \
        or item.get("new_session") == session_id


def audit(store: Any, task: str | None = None, session_id: str | None = None) -> dict[str, Any]:
    sessions = [item for item in store.status(include_all=True)["sessions"]
                if _session_matches(item, task, session_id)]
    decisions = [item for item in store.read_jsonl(store.decisions_path)
                 if not task or item.get("task_id") == task]
    overrides = [item for item in store.read_jsonl(store.overrides_path)
                 if _override_matches(item, session_id)]
    return {"sessions": sessions, "decisions": decisions, "overrides": overrides,
            "documents": store.documents, "claims": store.active_claims()}


def _corrupt_session_count(store: Any) -> int:
    corrupted = 0
    for path in store.sessions_dir.glob("*.json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            corrupted += 1
    return corrupted


def _write_probe_error(store: Any) -> str | None:
    try:
        probe = store.home / ".doctor_write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return f"目录不可写: {exc}"
    return None


def doctor(store: Any, load_ledger) -> dict[str, Any]:
    errors, warnings = [], []
    probe_error = _write_probe_error(store)
    if probe_error:
        errors.append(probe_error)
    ledger_available = True
    for label, check in (("documents.json", store.read_documents),
                         ("claims", store.active_claims), ("ledger", load_ledger)):
        try:
            check()
        except Exception as exc:
            if label == "ledger":
                ledger_available = False
            errors.append(f"{label}: {exc}" if label == "documents.json" else str(exc))
    corrupted = _corrupt_session_count(store)
    if corrupted:
        warnings.append(f"{corrupted} 个损坏 session 将在 status 时隔离")
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "home": str(store.home), "ledger": "available" if ledger_available else "degraded",
            "multi_machine_locks": "未验证；仅保证本机协调"}
