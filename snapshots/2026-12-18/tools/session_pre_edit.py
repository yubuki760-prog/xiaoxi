"""pre-edit 的优先级、权威、区域哈希与共享资产判定。"""
from __future__ import annotations

from typing import Any


def _priority_block(store: Any, rel: str, session_id: str | None) -> dict[str, Any] | None:
    priority = store.global_priority(rel, session_id)
    if not priority:
        return None
    return {
        "blocked": True, "exit_code": 8,
        "lines": [f"SESSION-GLOBAL-PRIORITY-ACTIVE decision={priority['decision_id']} "
                  f"owner={priority.get('owner_session', '')} priority=critical"],
        "next_action": "本路径由最高优先级专项预留；等待其完成、关闭或到期，不得抢占",
    }


def _authority_block(store: Any, rel: str, session_id: str | None) -> dict[str, Any] | None:
    task_id = store._read_session(session_id).get("task_id") if session_id else None
    conflicts = store.authority_conflicts(task=task_id, path=rel) if session_id else []
    if not conflicts:
        return None
    return {"blocked": True, "exit_code": 8,
            "lines": [f"SESSION-AUTHORITY-CONFLICT: {item['decision_ids']}" for item in conflicts],
            "next_action": "等待用户/Ω supersede 冲突决策并重读 current 文档"}


def _own_region_claim(claim: dict[str, Any], session_id: str, region: str) -> bool:
    if claim["session_id"] != session_id:
        return False
    if claim.get("mode") == "code_region":
        if not region:
            return True
        from code_region_index import region_overlaps

        return region_overlaps(claim.get("section", ""), region)
    return True


def _own_claim_sort_key(claim: dict[str, Any]) -> tuple[int, int, int]:
    """精确路径/区域优先于父目录；module:* 最弱，避免大区域遮蔽具体复核哈希。"""
    section = claim.get("section", "")
    path = str(claim.get("path") or "").rstrip("/\\")
    path_depth = path.count("/") if path else 0
    if claim.get("mode") != "code_region":
        return (2, 0, path_depth)
    if section == "module:*":
        return (1, 0, path_depth)
    return (3, len(section), path_depth)


def _select_own_claim(claims: list[dict[str, Any]], session_id: str,
                      region: str) -> dict[str, Any] | None:
    own = [item for item in claims if _own_region_claim(item, session_id, region)]
    return max(own, key=_own_claim_sort_key) if own else None


def _drift_decision(region: str, claim: dict[str, Any], current: str | None,
                    reviewed: Any) -> dict[str, Any]:
    scope = region or claim.get("section") or claim.get("mode") or "file"
    reviewed_text = reviewed[:12] if isinstance(reviewed, str) and reviewed else "unregistered"
    return {
        "blocked": True, "exit_code": 3,
        "lines": [f"SESSION-HASH-DRIFT region={scope} reviewed={reviewed_text} "
                  f"current={(current or 'missing')[:12]}"],
        "next_action": "文件在 review 后又发生变化；先核对差异，再 reconcile-region 或 reconcile --review-hashes 更新 reviewed hash",
    }


def _hash_drift(store: Any, rel: str, region: str, session_id: str,
                claims: list[dict[str, Any]]) -> dict[str, Any] | None:
    own_region = _select_own_claim(claims, session_id, region)
    session = store._read_session(session_id)
    reviewed_hashes = session.get("reviewed_hashes", {})
    if not own_region and rel not in reviewed_hashes:
        return None
    current = store._hash_target(rel)
    if own_region:
        has_review = "reviewed_hash" in own_region or "base_hash" in own_region
        reviewed = own_region.get("reviewed_hash", own_region.get("base_hash"))
    else:
        has_review, reviewed = True, reviewed_hashes[rel]
    if has_review and current == reviewed:
        return None
    return _drift_decision(region, own_region or {"section": "", "mode": "reviewed_unowned"},
                           current, reviewed)


def _shared_asset_decision(store: Any, rel: str,
                           claims: list[dict[str, Any]]) -> dict[str, Any]:
    if not store.is_shared_asset(rel):
        return {"blocked": False, "exit_code": 0, "lines": [], "not_checked": True}
    if claims:
        owner = claims[0]
        return {"blocked": True, "exit_code": 3,
                "lines": [f"SESSION-CLAIM-CONFLICT owner={owner['session_id']}"],
                "next_action": "共享资产需 Ω session 与 generated_assets claim"}
    return {"blocked": True, "exit_code": 8,
            "lines": ["SESSION-SHARED-ASSET-BLOCKED: 未提供 Ω session"],
            "next_action": "先 start --role omega，再 claim --mode generated_assets"}


def check(store: Any, path: str, session_id: str | None = None,
          region: str = "") -> dict[str, Any]:
    rel = store.normalize_path(path)
    if session_id:
        session = store._read_session(session_id)
        if session.get("status") in {"done", "stopped", "merged", "recovered"}:
            return {
                "blocked": True, "exit_code": 4,
                "lines": [f"SESSION-TERMINAL status={session.get('status')}；旧 token/会话不得继续写入"],
                "next_action": "新建 session 并重新 claim/reconcile；禁止恢复使用旧会话",
            }
    blocked = _priority_block(store, rel, session_id) or _authority_block(store, rel, session_id)
    if blocked:
        return blocked
    claims = [claim for claim in store.active_claims()
              if store._claim_covers(claim, rel, region)]
    if not session_id:
        return _shared_asset_decision(store, rel, claims)
    drift = _hash_drift(store, rel, region, session_id, claims)
    return drift or store._session_claim_decision(rel, session_id, claims)
