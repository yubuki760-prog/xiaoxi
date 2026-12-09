"""长篇状态审计报告的纯组装函数（不执行审计或读取工程）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def narrative_status(audit_ok: bool, failures: list[dict[str, Any]],
                     unverified: list[dict[str, Any]], skipped: list[dict[str, Any]]) -> str:
    if failures:
        return "failed"
    if unverified or skipped:
        return "unverified"
    if audit_ok:
        return "complete"
    return "limited"


def assemble_report(root: Path, max_llm_calls: int, allow_skipped: bool, *,
                    audit: dict[str, Any], state: dict[str, Any],
                    skipped: list[dict[str, Any]], failures: list[dict[str, Any]],
                    unverified: list[dict[str, Any]], limitations: list[dict[str, Any]],
                    narrative_failures: list[dict[str, Any]],
                    audit_ok: bool, audit_gate_ok: bool, notes: list[str]) -> dict[str, Any]:
    """保持 long_form_state_audit.build_report 的既有 JSON 结构。"""
    state_failures = [{"check": "state", **error} for error in state["errors"]]
    state_exit = 0 if state["state_ok"] else 1
    narrative_exit = 0 if audit_gate_ok else 1
    exit_code = 0 if state_exit == 0 and narrative_exit == 0 else 1
    status = narrative_status(audit_ok, narrative_failures, unverified, skipped)
    return {
        "schema_version": 1,
        "project": str(root),
        "max_llm_calls": max_llm_calls,
        "audit_ok": audit_ok,
        "audit_gate_ok": audit_gate_ok,
        "state_ok": state["state_ok"],
        "exit_code": exit_code,
        "exit_codes": {"state": state_exit, "narrative": narrative_exit},
        "state_integrity": {
            "ok": state["state_ok"], "failure_count": len(state_failures),
            "failure_counts": dict(state["failure_counts"]), "errors": state_failures,
        },
        "narrative_audit": {
            "status": status, "ok": audit_ok, "gate_ok": audit_gate_ok,
            "failure_count": len(narrative_failures),
            "skipped_count": len(skipped), "unverified_count": len(unverified),
            "limitation_count": len(limitations),
            "finding_count": len(audit.get("findings") or []),
        },
        "failure_counts": {
            "state": len(state_failures), "narrative": len(narrative_failures),
        },
        "skipped_allowed": allow_skipped,
        "skipped": skipped,
        "failures": failures,
        "limitations": limitations,
        "unverified": {
            "checks": unverified,
            "real_model_semantic_review": {
                "performed": False,
                "scope": "wrapper 未独立执行真实模型/语义复核，仅转述现有审计",
                "audit_reported_llm_calls": int(audit.get("llm_calls") or 0),
            },
        },
        "audit": audit,
        "state_checks": state,
        "chapter_files": state["chapter_files"],
        "notes": notes,
    }
