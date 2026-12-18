"""gate_issue_marker 后置流转：override 接管 / recheck 复检（按职责拆分）。

拆分依据：tools/file_size_guard.py 体积红线（gate_issue_marker.py 净增 >100 行须按职责拆模块）。
共享内部件从 gate_issue_marker 导入；主模块仅在 CLI 分发处惰性加载本模块，避免循环导入。
仅使用标准库。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

try:  # 兼容 python tools/gate_issue_marker.py 与 python -m tools...
    from .gate_issue_marker import (
        MarkerError,
        _atomic_write,
        _history,
        _read_json,
        _write_board,
        _write_handoff,
        issue_lock,
        issue_path,
        issues_dir,
        utc_now,
    )
    from .gi_handoff import apply_recheck, due_entries, select_recheck_due
except ImportError:  # pragma: no cover - 直接执行脚本时走此分支
    from gate_issue_marker import (
        MarkerError,
        _atomic_write,
        _history,
        _read_json,
        _write_board,
        _write_handoff,
        issue_lock,
        issue_path,
        issues_dir,
        utc_now,
    )
    from gi_handoff import apply_recheck, due_entries, select_recheck_due


def override_issue(
    root: Path, issue_id: str, *, old_session: str, new_session: str,
    reason: str, approved_by: str,
) -> dict[str, Any]:
    """用户/Ω 授权后接管他人陈旧认领；镜像 sessionctl override 的授权+审计流程。"""
    if not approved_by.strip():
        msg = "override 必须提供 --approved-by（user/Ω 授权来源）"
        raise MarkerError(msg)
    if not reason.strip():
        msg = "override 必须提供原因"
        raise MarkerError(msg)
    if not old_session or not new_session or old_session == new_session:
        msg = "override 需要不同的 old/new session"
        raise MarkerError(msg)
    root = Path(root)
    with issue_lock(root):
        issue = _read_json(issue_path(root, issue_id))
        if issue.get("owner_session") != old_session:
            msg = (
                f"事项由 {issue.get('owner_session') or '无'} 认领，"
                f"不是 {old_session}；无法 override"
            )
            raise MarkerError(msg)
        if issue["status"] != "in_progress":
            msg = f"只有 in_progress 事项可 override（当前 {issue['status']}）"
            raise MarkerError(msg)
        _history(
            issue, "override", new_session,
            old_session=old_session, reason=reason[:4000], approved_by=approved_by,
        )
        issue["owner_session"] = new_session
        issue["claimed_at"] = utc_now()
        _atomic_write(issue_path(root, issue_id), issue)
        _write_handoff(root, issue)
        _write_board(root)
        return issue


def recheck_issue(
    root: Path, issue_id: str, *, session: str, result: str, evidence: str,
) -> dict[str, Any]:
    """记录后续真实抽查；fail 重开，blocked 保留完成态但要求关注。"""
    result = result.lower().strip()
    if result not in {"pass", "fail", "blocked"}:
        msg = "recheck result 只能是 pass/fail/blocked"
        raise MarkerError(msg)
    if not evidence.strip():
        msg = "recheck 必须提供真实证据，禁止无证据标记 pass"
        raise MarkerError(msg)
    root = Path(root)
    with issue_lock(root):
        issue = _read_json(issue_path(root, issue_id))
        previous = issue["status"]
        at = utc_now()
        apply_recheck(issue, session=session, result=result, evidence=evidence, at=at)
        if result == "fail":
            action = "recheck_failed_reopened" if previous in {"completed", "cancelled"} else "recheck_failed"
            _history(issue, action, session, from_status=previous)
        else:
            _history(issue, f"recheck_{result}", session)
        _atomic_write(issue_path(root, issue_id), issue)
        _write_handoff(root, issue)
        _write_board(root)
        return issue


def recheck_due(root: Path, *, limit: int = 30) -> list[dict[str, Any]]:
    """开工抽查：活跃/关注项优先，其后为最近完成且尚未复验的项。"""
    with issue_lock(root, timeout=5):
        issues = [_read_json(path) for path in sorted(issues_dir(root).glob("GI-*.json"))]
    selected = select_recheck_due(issues, max(1, min(limit, 200)))
    return due_entries(selected, issues_dir(root))
