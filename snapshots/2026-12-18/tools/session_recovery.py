"""会话恢复与区域哈希对账；从 ControlStore 拆出的薄操作层。"""
from __future__ import annotations

from typing import Any

if __package__:
    from .session_control_store import (
        EXIT_CLAIM_CONFLICT,
        ControlError,
        _safe_text,
        now_iso,
    )
else:
    from session_control_store import (
        EXIT_CLAIM_CONFLICT,
        ControlError,
        _safe_text,
        now_iso,
    )


def classify(store: Any, session: dict[str, Any]) -> dict[str, Any]:
    if __package__:
        from .session_process_identity import classify as classify_process
    else:
        from session_process_identity import classify as classify_process

    return classify_process(session, stale_seconds=store.stale_seconds)


def _blocked_recovery(classification: dict[str, Any]) -> dict[str, Any]:
    return {
        "recovered": [], "would_recover": 0, "classification": classification,
        "blocked": True,
        "next_action": "仅 process_dead 可自动回收；存活/未知需用户明确 force，绝不杀进程",
    }


def _apply_recovery(store: Any, session: dict[str, Any], claims: list[dict[str, Any]],
                    *, session_id: str, approved_by: str, reason: str,
                    classification: dict[str, Any], force: bool) -> dict[str, Any]:
    timestamp = now_iso()
    for claim in claims:
        target = claim["path"] + ("#" + claim["section"] if claim.get("section") else "")
        store.release(session_id, target)
    session.update({
        "status": "recovered", "recovered_at": timestamp,
        "recover_approved_by": approved_by,
        "recover_reason": _safe_text(reason or classification["reason"], "recover_reason", 500),
        "recover_classification": classification, "claimed_targets": [],
    })
    store._save_session(session)
    store._append_event(store.events_path, {
        "at": timestamp, "event": "recover_session", "session_id": session_id,
        "approved_by": approved_by, "classification": classification,
        "released_claims": [item["path"] for item in claims], "force": force,
    })
    return {"recovered": [session_id], "would_recover": 1,
            "classification": classification, "released": len(claims)}


def _unreviewed_claims(store: Any, claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unreviewed = []
    for claim in claims:
        rel = claim["path"]
        current = store._hash_target(rel)
        has_review = "reviewed_hash" in claim or "base_hash" in claim
        reviewed = claim.get("reviewed_hash", claim.get("base_hash"))
        if not has_review or reviewed != current:
            unreviewed.append({
                "path": rel, "section": claim.get("section", ""),
                "reviewed_hash": reviewed, "current_hash": current,
            })
    return unreviewed


def _hash_blocked(classification: dict[str, Any], unreviewed: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "recovered": [], "would_recover": 1, "classification": classification,
        "blocked": True, "requires_reconcile": True, "unreviewed": unreviewed,
        "next_action": "先逐路径核对差异并 reconcile --review-hashes；未知改动须由 user/Ω 显式 --acknowledge-hash-drift 后才能释放",
    }


def _preview_recovery(classification: dict[str, Any], claims: list[dict[str, Any]],
                      unreviewed: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "recovered": [], "would_recover": 1, "classification": classification,
        "claims": [item["path"] for item in claims], "unreviewed": unreviewed,
        "requires_reconcile": bool(unreviewed),
    }


def _recovery_precheck(session: dict[str, Any], classification: dict[str, Any],
                       approved_by: str, force: bool) -> dict[str, Any] | None:
    if session.get("status") in {"done", "stopped", "merged", "recovered"}:
        return {"recovered": [], "would_recover": 0, "classification": classification}
    if classification["state"] != "process_dead" and not force:
        return _blocked_recovery(classification)
    return None


def _recover_locked(store: Any, session_id: str, *, approved_by: str,
                    apply: bool, force: bool, reason: str,
                    acknowledge_hash_drift: bool) -> dict[str, Any]:
    session = store._read_session(session_id)
    classification = classify(store, session)
    precheck = _recovery_precheck(session, classification, approved_by, force)
    if precheck is not None:
        return precheck
    claims = [item for item in store.active_claims() if item.get("session_id") == session_id]
    unreviewed = _unreviewed_claims(store, claims)
    if unreviewed and apply and not acknowledge_hash_drift:
        return _hash_blocked(classification, unreviewed)
    if not apply:
        return _preview_recovery(classification, claims, unreviewed)
    result = _apply_recovery(
        store, session, claims, session_id=session_id, approved_by=approved_by,
        reason=reason, classification=classification, force=force,
    )
    result["acknowledge_hash_drift"] = acknowledge_hash_drift
    result["unreviewed_at_recovery"] = unreviewed
    return result


def recover_session(
    store: Any, session_id: str, *, approved_by: str,
    apply: bool = False, force: bool = False, reason: str = "",
    acknowledge_hash_drift: bool = False,
) -> dict[str, Any]:
    if approved_by not in {"user", "omega"}:
        msg = "recover-session 必须记录 user/omega 授权"
        raise ControlError(msg, 8)
    with store._global_lock():
        return _recover_locked(
            store, session_id, approved_by=approved_by, apply=apply, force=force,
            reason=reason, acknowledge_hash_drift=acknowledge_hash_drift,
        )


def _region_candidates(store: Any, session_id: str, rel: str, region: str) -> list[dict[str, Any]]:
    return [item for item in store.active_claims()
            if item["session_id"] == session_id
            and item["path"].casefold() == rel.casefold()
            and (not region or store._claim_covers(item, rel, region))]


def _region_claim(store: Any, session_id: str, rel: str, region: str) -> dict[str, Any]:
    claims = _region_candidates(store, session_id, rel, region)
    exact = next((item for item in claims if item.get("section", "") == region), None)
    claim = exact or (claims[0] if len(claims) == 1 else None)
    if not claim or claim.get("status") != "active":
        msg = "本会话没有唯一匹配的 active claim；请用 --section 指定精确区域"
        raise ControlError(msg, EXIT_CLAIM_CONFLICT)
    return claim


def reconcile_region(store: Any, session_id: str, path: str, region: str) -> dict[str, Any]:
    rel = store.normalize_path(path)
    with store._global_lock(), store._path_lock(rel):
        claim = _region_claim(store, session_id, rel, region)
        current = store._hash_target(rel)
        claim["reviewed_hash"] = current
        claim["reviewed_at"] = now_iso()
        claim_region = claim.get("section", "")
        store._write_json(store._claim_path(rel, claim_region), claim)
        return {"path": rel, "region": claim_region, "reviewed_hash": current}
