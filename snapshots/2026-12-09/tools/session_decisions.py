"""decision supersede、scope 冲突与文档权威；由 ControlStore 薄委托调用。"""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any

from session_control_store import (
    EXIT_AUTHORITY_CONFLICT,
    EXIT_BAD_ARGUMENT,
    EXIT_STORAGE,
    ControlError,
    _safe_text,
    now_iso,
)


def _bind_one_document(store: Any, record: dict[str, Any], kind: str, value: str) -> None:
    normalized = store.normalize_path(value)
    old = record.get(kind)
    if old and old != normalized and old not in record["superseded_documents"]:
        record["superseded_documents"].append(old)
    record[kind] = normalized


def _bind_document_fields(store: Any, record: dict[str, Any], spec: str | None,
                          tasks: str | None, handoffs: list[str] | None) -> None:
    for kind, value in (("current_spec", spec), ("current_tasks", tasks)):
        if value:
            _bind_one_document(store, record, kind, value)
    if not handoffs:
        return
    normalized_handoffs = [store.normalize_path(item) for item in handoffs]
    old = record.get("current_handoff")
    if old and old not in normalized_handoffs and old not in record["superseded_documents"]:
        record["superseded_documents"].append(old)
    record["current_handoff"] = normalized_handoffs[-1]


def update_document_record(store: Any, task: str, decision_id: str, timestamp: str,
                           supersedes: list[str], spec: str | None, tasks: str | None,
                           handoffs: list[str] | None) -> None:
    record = store.documents.get(task, {})
    record.update({"task_id": task, "updated_at": timestamp, "status": "current"})
    ids = set(record.get("decision_ids", [])) | {decision_id, *supersedes}
    record["decision_ids"] = sorted(ids)
    record.setdefault("superseded_documents", [])
    _bind_document_fields(store, record, spec, tasks, handoffs)
    store.documents[task] = record


def _decision_payload(store: Any, decision_id: str, task: str, timestamp: str,
                      actor: str, summary: str, topic: str, supersedes: list[str],
                      spec: str | None, tasks: str | None, handoffs: list[str] | None,
                      scope_paths: list[str] | None, source_ref: str,
                      scope: str = "task", priority: str = "normal",
                      owner_session: str = "", expires_at: str = "") -> dict[str, Any]:
    return {
        "decision_id": decision_id, "task_id": task, "decided_at": timestamp,
        "actor": actor, "summary": summary, "topic": topic, "priority": priority,
        "owner_session": owner_session, "expires_at": expires_at, "status": "active",
        "scope": {
            "kind": scope,
            "paths": [store.normalize_path(item) for item in (scope_paths or [])],
        },
        "supersedes": supersedes,
        "documents": {"spec": store.normalize_path(spec) if spec else "",
                      "tasks": store.normalize_path(tasks) if tasks else "",
                      "handoffs": [store.normalize_path(item) for item in (handoffs or [])]},
        "source_ref": _safe_text(source_ref, "source_ref", 300),
    }


def _validate_decision(actor: str, scope: str, priority: str, expires_at: str) -> str:
    if actor not in {"user", "omega", "session"}:
        msg = "actor 只能是 user/omega/session"
        raise ControlError(msg)
    if scope not in {"task", "global"}:
        msg = "decision scope 只能是 task/global"
        raise ControlError(msg)
    if priority not in {"normal", "high", "critical"}:
        msg = "priority 只能是 normal/high/critical"
        raise ControlError(msg)
    if not expires_at:
        return ""
    try:
        parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC).isoformat()
    except ValueError as exc:
        msg = "expires_at 必须是 ISO-8601 时间"
        raise ControlError(msg) from exc


def _new_decision_id(records: list[dict[str, Any]]) -> str:
    today = time.strftime("%Y%m%d")
    prefix = f"D-{today}-"
    sequence = sum(1 for item in records
                   if str(item.get("decision_id", "")).startswith(prefix)) + 1
    return f"{prefix}{sequence:03d}"


def _is_protected_decision(item: dict[str, Any]) -> bool:
    return (item.get("scope") or {}).get("kind") == "global" or item.get("priority") == "critical"


def _validate_supersedes(records: list[dict[str, Any]], supersedes: list[str],
                         actor: str = "user") -> None:
    known = {item["decision_id"]: item for item in records}
    missing = [item for item in supersedes if item not in known]
    if missing:
        message = f"待 supersede 的决策不存在: {missing}"
        raise ControlError(message, EXIT_BAD_ARGUMENT)
    if actor != "session":
        return
    protected = [decision_id for decision_id in supersedes
                 if _is_protected_decision(known[decision_id])]
    if protected:
        message = f"session 不得 supersede global/critical 决策: {protected}"
        raise ControlError(message, EXIT_AUTHORITY_CONFLICT)


def decide(store: Any, task: str, summary: str, topic: str = "general", actor: str = "user",
           supersedes: list[str] | None = None, spec: str | None = None,
           tasks: str | None = None, handoffs: list[str] | None = None,
           scope_paths: list[str] | None = None, source_ref: str = "",
           scope: str = "task", priority: str = "normal", owner_session: str = "",
           expires_at: str = "") -> dict[str, Any]:
    task = _safe_text(task, "task", 160)
    summary = _safe_text(summary, "summary", 1000)
    topic = _safe_text(topic, "topic", 120)
    actor = _safe_text(actor, "actor", 40)
    if actor == "session" and (scope == "global" or priority == "critical"):
        msg = "session 不得创建或替代 global/critical 决策；需 user/omega 授权"
        raise ControlError(msg, EXIT_AUTHORITY_CONFLICT)
    expires_at = _validate_decision(actor, scope, priority, expires_at)
    supersedes = supersedes or []
    with store._global_lock():
        store.documents = store.read_documents()
        records = store.read_jsonl(store.decisions_path)
        decision_id = _new_decision_id(records)
        _validate_supersedes(records, supersedes, actor)
        timestamp = now_iso()
        decision = _decision_payload(
            store, decision_id, task, timestamp, actor, summary, topic, supersedes,
            spec, tasks, handoffs, scope_paths, source_ref, scope, priority,
            owner_session, expires_at,
        )
        store._append_jsonl(store.decisions_path, decision)
        update_document_record(store, task, decision_id, timestamp, supersedes, spec, tasks, handoffs)
        store._write_json(store.documents_path, store.documents)
        return decision


def _decision_expired(item: dict[str, Any], now: datetime | None = None) -> bool:
    raw = str(item.get("expires_at") or "")
    if not raw:
        return False
    try:
        expires = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        decision_id = item.get("decision_id", "?")
        message = f"决策 {decision_id} 的 expires_at 损坏，fail-closed；需 user/omega 修复或关闭"
        raise ControlError(message, EXIT_STORAGE) from exc
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    current = now or datetime.now(UTC)
    return current.astimezone(UTC) >= expires.astimezone(UTC)


def active_decisions(store: Any, task: str | None = None) -> list[dict[str, Any]]:
    records = store.read_jsonl(store.decisions_path)
    superseded = {old for item in records for old in item.get("supersedes", [])}
    return [
        item for item in records
        if item.get("decision_id") not in superseded
        and item.get("status", "active") == "active"
        and not _decision_expired(item)
        and (task is None or item.get("task_id") == task)
    ]


def _priority_covers(store: Any, item: dict[str, Any], normalized: str,
                     session_id: str | None) -> bool:
    scope = item.get("scope") or {}
    if scope.get("kind", "task") != "global" or item.get("priority") != "critical":
        return False
    owner = str(item.get("owner_session") or "")
    if session_id and owner == session_id:
        return False
    paths = scope.get("paths") or []
    return not paths or any(store._covers(path, normalized) for path in paths)


def global_priority(store: Any, target: str, session_id: str | None = None) -> dict[str, Any] | None:
    normalized = store.normalize_path(target)
    return next((item for item in active_decisions(store)
                 if _priority_covers(store, item, normalized, session_id)), None)


def close_decision(store: Any, decision_id: str, *, actor: str = "user",
                   reason: str = "") -> dict[str, Any]:
    if actor not in {"user", "omega"}:
        msg = "close decision 只能由 user/omega 执行"
        raise ControlError(msg)
    with store._global_lock():
        records = store.read_jsonl(store.decisions_path)
        target = next((item for item in records if item.get("decision_id") == decision_id), None)
        if target is None:
            msg = f"未知 decision: {decision_id}"
            raise ControlError(msg, EXIT_BAD_ARGUMENT)
        closure = {
            "decision_id": decision_id, "closed_at": now_iso(), "closed_by": actor,
            "close_reason": _safe_text(reason, "close_reason", 500), "status": "closed",
        }
        store._append_jsonl(store.home / "decision_closures.jsonl", closure)
        target["status"] = "closed"
        target.update({key: value for key, value in closure.items() if key != "decision_id"})
        temporary = store.decisions_path.with_suffix(".jsonl.tmp")
        lines = [json.dumps(item, ensure_ascii=False) for item in records]
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        temporary.replace(store.decisions_path)
        return target


def scope_applies(store: Any, decision: dict[str, Any], target: str) -> bool:
    from session_decision_documents import scope_applies as impl

    return impl(store, decision, target)


def scope_overlaps(store: Any, left: dict[str, Any], right: dict[str, Any]) -> bool:
    from session_decision_documents import scope_overlaps as impl

    return impl(store, left, right)


def conflict_components(store: Any, items: list[dict[str, Any]],
                        target: str | None) -> list[list[dict[str, Any]]]:
    from session_decision_documents import conflict_components as impl

    return impl(store, items, target)


def authority_conflicts(store: Any, task: str | None = None,
                        path: str | None = None) -> list[dict[str, Any]]:
    from session_decision_documents import authority_conflicts as impl

    return impl(store, active_decisions(store, task), task, path)


def bind_doc(store: Any, task: str, kind: str, path: str, decision_id: str,
             status: str = "current") -> dict[str, Any]:
    from session_decision_documents import bind_doc as impl

    active = {item["decision_id"] for item in active_decisions(store, task)}
    return impl(store, task, kind, path, decision_id, status, active)


def document_authority(store: Any, task: str, kind: str, path: str) -> str:
    from session_decision_documents import document_authority as impl

    return impl(store, task, kind, path)
