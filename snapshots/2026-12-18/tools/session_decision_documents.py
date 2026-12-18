"""决策文档权威绑定与 scope 冲突分析；从 session_decisions 拆出。"""
from __future__ import annotations

from typing import Any

if __package__:
    from .session_control_store import EXIT_AUTHORITY_CONFLICT, ControlError, now_iso
else:
    from session_control_store import EXIT_AUTHORITY_CONFLICT, ControlError, now_iso


def scope_applies(store: Any, decision: dict[str, Any], target: str) -> bool:
    paths = decision.get("scope", {}).get("paths", [])
    return not paths or any(store._covers(item, target) for item in paths)


def scope_overlaps(store: Any, left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_paths = left.get("scope", {}).get("paths", [])
    right_paths = right.get("scope", {}).get("paths", [])
    if not left_paths or not right_paths:
        return True
    return any(store._covers(a, b) for a in left_paths for b in right_paths)


def grow_component(store: Any, remaining: list[dict[str, Any]]) -> list[dict[str, Any]]:
    component = [remaining.pop(0)]
    changed = True
    while changed:
        changed = False
        for candidate in list(remaining):
            if any(scope_overlaps(store, member, candidate) for member in component):
                component.append(candidate)
                remaining.remove(candidate)
                changed = True
    return component


def conflict_components(store: Any, items: list[dict[str, Any]],
                        target: str | None) -> list[list[dict[str, Any]]]:
    if target:
        relevant = [item for item in items if scope_applies(store, item, target)]
        return [relevant] if len(relevant) >= 2 else []
    remaining = list(items)
    components = []
    while remaining:
        component = grow_component(store, remaining)
        if len(component) >= 2:
            components.append(component)
    return components


def authority_conflicts(store: Any, active: list[dict[str, Any]], task: str | None,
                        path: str | None) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for decision in active:
        groups.setdefault((decision["task_id"], decision.get("topic", "general")), []).append(decision)
    normalized_path = store.normalize_path(path) if path else None
    conflicts = []
    for (task_id, topic), items in groups.items():
        if len(items) < 2:
            continue
        components = conflict_components(store, items, normalized_path)
        conflicts.extend({
            "task_id": task_id, "topic": topic,
            "decision_ids": [item["decision_id"] for item in component],
            "scope_paths": sorted({p for item in component
                                   for p in item.get("scope", {}).get("paths", [])}),
            "action": "暂停相关实施；由用户/Ω 新 decision 显式 supersede 冲突方",
        } for component in components)
    return conflicts


def _apply_document_binding(record: dict[str, Any], field: str, normalized: str,
                           status: str, decision_id: str) -> None:
    record.setdefault("decision_ids", []).append(decision_id)
    superseded = record.setdefault("superseded_documents", [])
    old = record.get(field)
    if status == "historical" and old == normalized:
        message = "该路径仍是当前文档，不能同时标为 historical；请先绑定替代当前文档"
        raise ControlError(message, EXIT_AUTHORITY_CONFLICT,
                           {"kind": field, "path": normalized})
    if status == "current":
        if old and old != normalized and old not in superseded:
            superseded.append(old)
        record[field] = normalized
    elif normalized not in superseded:
        superseded.append(normalized)
    record["updated_at"] = now_iso()


def bind_doc(store: Any, task: str, kind: str, path: str, decision_id: str,
             status: str, active_ids: set[str]) -> dict[str, Any]:
    if kind not in {"spec", "tasks", "handoff"} or status not in {"current", "historical"}:
        message = "bind-doc: kind=spec/tasks/handoff, status=current/historical"
        raise ControlError(message)
    if decision_id not in active_ids:
        message = "只有 active decision 能转移文档权威；mtime/文件名不能"
        raise ControlError(message, EXIT_AUTHORITY_CONFLICT, {"decision_id": decision_id})
    normalized = store.normalize_path(path)
    with store._global_lock():
        store.documents = store.read_documents()
        record = store.documents.get(task, {"task_id": task, "decision_ids": [],
                                            "superseded_documents": []})
        field = {"spec": "current_spec", "tasks": "current_tasks",
                 "handoff": "current_handoff"}[kind]
        _apply_document_binding(record, field, normalized, status, decision_id)
        store.documents[task] = record
        store._write_json(store.documents_path, store.documents)
        return record


def document_authority(store: Any, task: str, kind: str, path: str) -> str:
    normalized = store.normalize_path(path)
    record = store.documents.get(task, {})
    field = {"spec": "current_spec", "tasks": "current_tasks",
             "handoff": "current_handoff"}.get(kind)
    if not field:
        message = "kind 只能是 spec/tasks/handoff"
        raise ControlError(message)
    if record.get(field) == normalized:
        return "current"
    if normalized in record.get("superseded_documents", []):
        return "historical"
    return "unregistered"
