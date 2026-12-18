#!/usr/bin/env python3
"""总闸/重复事项的跨会话文件标记。

每个事项一个 JSON，BOARD.md 为可随时重读的实时看板。所有读改写均在
跨进程锁内完成；完成保留原文件，不删除，避免重复判断和历史丢失。

仅使用标准库。CLI 的 --root 供测试隔离，生产默认自动定位项目根。
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import time
import uuid
from collections.abc import Generator, Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:  # 兼容 python tools/gate_issue_marker.py 与 python -m tools...
    from .gi_handoff import handoff_path, render_board, render_handoff
except ImportError:  # pragma: no cover - 直接执行脚本时走此分支
    from gi_handoff import handoff_path, render_board, render_handoff

SCHEMA_VERSION = 1
STATUSES = {"open", "in_progress", "completed", "cancelled"}
ACTIVE_STATUSES = {"open", "in_progress"}
CATEGORIES = {
    "gate_failure", "duplicate", "shared_asset", "baseline", "flake",
    "environment", "external", "manual", "other",
}


class MarkerError(ValueError):
    """标记不存在、状态非法、锁繁忙或数据损坏。"""


def utc_now() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def issues_dir(root: Path) -> Path:
    return root / "test_output" / "gate_issues"


def board_path(root: Path) -> Path:
    return issues_dir(root) / "BOARD.md"


def _write_handoff(root: Path, issue: dict[str, Any]) -> None:
    path = handoff_path(issues_dir(root), issue["issue_id"])
    _atomic_write(path, render_handoff(issue))


def issue_path(root: Path, issue_id: str) -> Path:
    if not issue_id.startswith("GI-") or any(ch not in "GI-0123456789abcdef" for ch in issue_id):
        msg = f"非法 issue_id: {issue_id}"
        raise MarkerError(msg)
    path = issues_dir(root) / f"{issue_id}.json"
    if not path.is_file():
        msg = f"事项不存在: {issue_id}"
        raise MarkerError(msg)
    return path


@contextlib.contextmanager
def issue_lock(root: Path, timeout: float = 30.0) -> Generator[None, None, None]:
    """同一项目的事项读改写锁；锁文件不承载状态，可保留。"""
    directory = issues_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ".write.lock"
    deadline = time.monotonic() + timeout
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            while True:
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        msg = "总闸事项锁繁忙，请稍后重试"
                        raise MarkerError(msg) from None
                    time.sleep(0.08)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _atomic_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        text = payload if isinstance(payload, str) else json.dumps(
            payload, ensure_ascii=False, indent=2, sort_keys=True,
        ) + "\n"
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"事项文件无法读取: {path.name}: {exc}"
        raise MarkerError(msg) from exc
    if not isinstance(payload, dict):
        msg = f"事项根节点必须是对象: {path.name}"
        raise MarkerError(msg)
    if payload.get("schema_version") != SCHEMA_VERSION:
        msg = f"{path.name} 不支持的 schema_version={payload.get('schema_version')}"
        raise MarkerError(msg)
    if payload.get("status") not in STATUSES:
        msg = f"{path.name} 状态非法: {payload.get('status')}"
        raise MarkerError(msg)
    return payload


def _new_id(now: datetime | None = None) -> str:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"GI-{stamp}-{uuid.uuid4().hex[:6]}"


def _normalize_files(files: Iterable[str] | str | None) -> list[str]:
    if isinstance(files, str):
        files = [files]
    result = []
    for item in files or []:
        value = str(item).strip().replace("\\", "/")
        if value and value not in result:
            result.append(value)
    return result[:30]


def _reporter(session: str, source: str, run_id: str, evidence: str) -> dict[str, Any]:
    return {
        "at": utc_now(), "session": session or "unknown", "source": source or "manual",
        "run_id": run_id or "", "evidence": (evidence or "")[:4000],
    }


def _find_by_dedupe(root: Path, dedupe_key: str) -> dict[str, Any] | None:
    if not dedupe_key:
        return None
    matches = []
    for path in sorted(issues_dir(root).glob("GI-*.json")):
        issue = _read_json(path)
        if issue.get("dedupe_key") == dedupe_key:
            matches.append(issue)
    if len(matches) > 1:
        msg = f"dedupe_key 对应多个事项，需人工合并: {dedupe_key}"
        raise MarkerError(msg)
    return matches[0] if matches else None


def _history(issue: dict[str, Any], action: str, session: str, **extra: Any) -> None:
    issue.setdefault("history", []).append({
        "at": utc_now(), "action": action, "session": session or "unknown", **extra,
    })
    issue["updated_at"] = utc_now()


def _write_board(root: Path) -> None:
    issues = [_read_json(path) for path in sorted(issues_dir(root).glob("GI-*.json"))]
    _atomic_write(board_path(root), render_board(issues, utc_now()) + "\n")


def _new_issue(
    *, category: str, title: str, dedupe_key: str, session: str,
    files: Iterable[str] | str | None, evidence: str, run_id: str,
    priority: str, note: str, reporter: dict[str, Any],
) -> dict[str, Any]:
    now = utc_now()
    return {
        "schema_version": SCHEMA_VERSION, "issue_id": _new_id(),
        "created_at": now, "updated_at": now, "category": category,
        "title": title[:500], "dedupe_key": dedupe_key.strip()[:1000],
        "priority": priority, "status": "open", "owner_session": "",
        "created_by": session or "unknown", "files": _normalize_files(files),
        "occurrence_count": 1, "seen_run_ids": [run_id] if run_id else [],
        "duplicate_count": 0, "recurrence_count": 0, "needs_attention": False,
        "reporters": [reporter], "evidence": [evidence[:4000]] if evidence else [],
        "notes": [note[:2000]] if note else [], "related_issue_ids": [],
        "history": [], "resolution": None, "completed_at": None, "completed_by": "",
    }


def _merge_repeat_report(
    issue: dict[str, Any], *, reporter: dict[str, Any],
    files: Iterable[str] | str | None, evidence: str, run_id: str,
    note: str, was_completed: bool,
) -> None:
    issue["occurrence_count"] = int(issue.get("occurrence_count", 1)) + 1
    issue["last_seen_at"] = reporter["at"]
    if run_id:
        issue["seen_run_ids"] = [*issue.get("seen_run_ids", []), run_id][-60:]
    issue["reporters"] = [*issue.get("reporters", []), reporter][-30:]
    if evidence and evidence not in issue.get("evidence", []):
        issue["evidence"] = [*issue.get("evidence", []), evidence[:4000]][-30:]
    for file in _normalize_files(files):
        if file not in issue.setdefault("files", []):
            issue["files"].append(file)
    if note:
        issue.setdefault("notes", []).append(note[:2000])
    if not was_completed:
        issue["duplicate_count"] = int(issue.get("duplicate_count", 0)) + 1
        return
    issue["recurrence_count"] = int(issue.get("recurrence_count", 0)) + 1
    issue["needs_attention"] = True
    issue["recurrence"] = {
        "at": reporter["at"], "run_id": run_id, "session": reporter["session"],
        "evidence": evidence[:4000],
        "instruction": "已完成事项再次出现；总闸核对后确认复发再 reopen，不自动改回 open。",
    }


def report_issue(
    root: Path, *, category: str, title: str, dedupe_key: str = "",
    session: str = "", source: str = "manual", files: Iterable[str] | str | None = None,
    evidence: str = "", run_id: str = "", priority: str = "normal",
    note: str = "",
) -> dict[str, Any]:
    if category not in CATEGORIES:
        msg = f"未知 category={category}；可选 {sorted(CATEGORIES)}"
        raise MarkerError(msg)
    title = title.strip()
    if not title:
        msg = "title 不能为空"
        raise MarkerError(msg)
    if priority not in {"low", "normal", "high", "critical"}:
        msg = "priority 只能是 low/normal/high/critical"
        raise MarkerError(msg)
    root = Path(root)
    reporter = _reporter(session, source, run_id, evidence)
    with issue_lock(root):
        existing = _find_by_dedupe(root, dedupe_key.strip()) if dedupe_key.strip() else None
        if existing is None:
            issue = _new_issue(
                category=category, title=title, dedupe_key=dedupe_key,
                session=session, files=files, evidence=evidence,
                run_id=run_id, priority=priority, note=note, reporter=reporter,
            )
            _history(issue, "reported", session, run_id=run_id)
            _atomic_write(issues_dir(root) / f"{issue['issue_id']}.json", issue)
            _write_handoff(root, issue)
            _write_board(root)
            return {"created": True, "duplicate": False, "issue": issue}

        issue = existing
        same_run = bool(run_id and run_id in set(issue.get("seen_run_ids", [])))
        if same_run:
            _write_handoff(root, issue)
            return {"created": False, "duplicate": True, "idempotent": True, "issue": issue}
        was_completed = issue.get("status") == "completed"
        _merge_repeat_report(
            issue, reporter=reporter, files=files, evidence=evidence,
            run_id=run_id, note=note, was_completed=was_completed,
        )
        _history(issue, "recurrence_reported" if was_completed else "duplicate_reported", session, run_id=run_id)
        _atomic_write(issue_path(root, issue["issue_id"]), issue)
        _write_handoff(root, issue)
        _write_board(root)
        return {"created": False, "duplicate": True, "issue": issue}


def load_issue(root: Path, issue_id: str) -> dict[str, Any]:
    with issue_lock(root, timeout=5):
        return _read_json(issue_path(root, issue_id))


def claim_issue(root: Path, issue_id: str, *, session: str) -> dict[str, Any]:
    if not session:
        msg = "claim 必须提供 --session"
        raise MarkerError(msg)
    root = Path(root)
    with issue_lock(root):
        issue = _read_json(issue_path(root, issue_id))
        owner = issue.get("owner_session")
        if issue["status"] == "completed":
            msg = "事项已完成；若再次失败请使用 reopen"
            raise MarkerError(msg)
        if owner and owner != session and issue["status"] == "in_progress":
            msg = f"事项已被 {owner} 认领；不得重复处理"
            raise MarkerError(msg)
        if issue["status"] == "cancelled":
            msg = "事项已取消"
            raise MarkerError(msg)
        if issue["status"] != "in_progress" or owner != session:
            issue["status"] = "in_progress"
            issue["owner_session"] = session
            issue["claimed_at"] = utc_now()
            issue["needs_attention"] = False
            _history(issue, "claimed", session)
            _atomic_write(issue_path(root, issue_id), issue)
            _write_handoff(root, issue)
            _write_board(root)
        return issue


def _link_canonical(root: Path, issue_id: str, *, duplicate_of: str, session: str) -> None:
    canonical = _read_json(issue_path(root, duplicate_of))
    if canonical["issue_id"] == issue_id:
        msg = "不能把自己标记为自己的重复项"
        raise MarkerError(msg)
    if issue_id not in canonical.setdefault("related_issue_ids", []):
        canonical["related_issue_ids"].append(issue_id)
    _history(canonical, "duplicate_linked", session, duplicate_id=issue_id)
    _atomic_write(issue_path(root, canonical["issue_id"]), canonical)
    _write_handoff(root, canonical)


def _guard_completion(issue: dict[str, Any], session: str) -> dict[str, Any] | None:
    if issue["status"] == "completed":
        if issue.get("completed_by") == session:
            return {"idempotent": True, **issue}
        msg = f"事项已由 {issue.get('completed_by')} 完成；不得重复改写"
        raise MarkerError(msg)
    owner = issue.get("owner_session")
    if issue["status"] == "in_progress" and owner and owner != session:
        msg = f"事项由 {owner} 处理，{session} 不能代为完成"
        raise MarkerError(msg)
    return None


def complete_issue(
    root: Path, issue_id: str, *, session: str, resolution: str,
    evidence: Iterable[str] | str | None = None,
    changed_files: Iterable[str] | str | None = None,
    duplicate_of: str = "",
) -> dict[str, Any]:
    if not resolution.strip() and not duplicate_of:
        msg = "complete 必须提供 resolution 或 duplicate_of"
        raise MarkerError(msg)
    if isinstance(evidence, str):
        evidence = [evidence]
    root = Path(root)
    with issue_lock(root):
        issue = _read_json(issue_path(root, issue_id))
        idempotent = _guard_completion(issue, session)
        if idempotent is not None:
            return idempotent
        if duplicate_of:
            _link_canonical(root, issue_id, duplicate_of=duplicate_of, session=session)
        issue["status"] = "completed"
        issue["needs_attention"] = False
        issue["completed_at"] = utc_now()
        issue["completed_by"] = session
        issue["resolution"] = {
            "summary": resolution.strip()[:4000],
            "evidence": [str(x)[:4000] for x in (evidence or []) if str(x).strip()][:30],
            "changed_files": _normalize_files(changed_files),
            "duplicate_of": duplicate_of,
        }
        _history(issue, "completed", session, duplicate_of=duplicate_of)
        _atomic_write(issue_path(root, issue_id), issue)
        _write_handoff(root, issue)
        _write_board(root)
        return issue


def reopen_issue(root: Path, issue_id: str, *, session: str, reason: str) -> dict[str, Any]:
    if not reason.strip():
        msg = "reopen 必须提供原因和新证据"
        raise MarkerError(msg)
    root = Path(root)
    with issue_lock(root):
        issue = _read_json(issue_path(root, issue_id))
        if issue["status"] not in {"completed", "cancelled"}:
            msg = "只有 completed/cancelled 事项需要 reopen"
            raise MarkerError(msg)
        previous = issue["status"]
        issue["status"] = "open"
        issue["owner_session"] = ""
        issue["needs_attention"] = False
        issue["reopened_at"] = utc_now()
        issue["reopen_reason"] = reason[:4000]
        issue["resolution"] = None
        issue["completed_at"] = None
        issue["completed_by"] = ""
        _history(issue, "reopened", session, from_status=previous, reason=reason[:4000])
        _atomic_write(issue_path(root, issue_id), issue)
        _write_handoff(root, issue)
        _write_board(root)
        return issue


def _followup(name: str) -> Any:
    """惰性取后置流转模块（override/recheck）函数，避免与 followup 模块循环导入。"""
    try:
        from .gate_issue_marker_followup import override_issue, recheck_due, recheck_issue
    except ImportError:  # pragma: no cover - 直接执行脚本时走此分支
        from gate_issue_marker_followup import override_issue, recheck_due, recheck_issue
    funcs = {"override_issue": override_issue, "recheck_issue": recheck_issue, "recheck_due": recheck_due}
    return funcs[name]


def backfill_handoffs(root: Path) -> dict[str, int]:
    """为历史 GI 补生成导航卡；不推断或伪造修复与复验结论。"""
    with issue_lock(root):
        issues = [_read_json(path) for path in sorted(issues_dir(root).glob("GI-*.json"))]
        for issue in issues:
            _write_handoff(root, issue)
        _write_board(root)
    return {"total": len(issues), "written": len(issues)}


def mark_duplicate(root: Path, issue_id: str, *, canonical_id: str, session: str, note: str = "") -> dict[str, Any]:
    return complete_issue(
        root, issue_id, session=session, resolution=note or "重复事项，合并到主事项",
        duplicate_of=canonical_id,
    )


def _gate_targets(name: str, tail: str) -> list[str]:
    failed_nodes = re.findall(r"^FAILED\s+([^\s]+)", tail, flags=re.MULTILINE)
    ratchet = re.findall(
        r"^\s*((?:ruff|vulture|radon|bandit)\|[^\s|]+\|[^\s]+)\s+基线",
        tail, flags=re.MULTILINE,
    )
    return failed_nodes[:30] or ratchet[:50] or [name]


def _ingest_one_gate_result(
    root: Path, result: dict[str, Any], *, session: str, run: str,
) -> dict[str, list[Any]]:
    name = str(result.get("name") or "未命名闸项")
    tail = str(result.get("tail") or "")
    created, merged, items = [], [], []
    for target in _gate_targets(name, tail):
        match = re.search(r"(?:tests|core|tools|launcher)/[^\s:]+\.py", target)
        response = report_issue(
            root, category="gate_failure", title=f"{name}: {target}"[:500],
            dedupe_key=f"gate:{name}|{target}", session=session,
            source="gate_report", files=[match.group(0)] if match else [],
            evidence=tail[-3500:], run_id=run, priority="high",
            note=f"returncode={result.get('returncode')}; duration={result.get('duration_seconds')}",
        )
        issue_id = response["issue"]["issue_id"]
        (created if response["created"] else merged).append(issue_id)
        items.append({"gate": name, "target": target, "issue_id": issue_id})
    return {"created": created, "merged": merged, "items": items}


def ingest_gate_report(
    root: Path, report_path: Path, *, session: str = "gate", run_id: str = "",
) -> dict[str, Any]:
    """从 regression_gate_last_run.json 登记失败；成功项不自动完成人工修复。

    已完成的同一失败再次出现只标记复发；真正修复并通过后，由总闸会话
    核对对应 issue，再调用 complete --evidence <本轮通过证据>。
    """
    try:
        payload = json.loads(Path(report_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"总闸报告无法读取: {report_path}: {exc}"
        raise MarkerError(msg) from exc
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        msg = "总闸报告缺少 results 列表"
        raise MarkerError(msg)
    run = run_id or f"report-mtime-{int(Path(report_path).stat().st_mtime)}"
    created, merged, failed = [], [], []
    for result in results:
        if isinstance(result, dict) and not result.get("success"):
            counts = _ingest_one_gate_result(root, result, session=session, run=run)
            created.extend(counts["created"])
            merged.extend(counts["merged"])
            failed.extend(counts["items"])
    with issue_lock(root):
        _write_board(root)
    return {"run_id": run, "failed_count": len(failed), "created": created,
            "merged": merged, "items": failed}


def list_issues(root: Path, *, status: str = "active", limit: int = 100) -> list[dict[str, Any]]:
    with issue_lock(root, timeout=5):
        issues = [_read_json(path) for path in sorted(issues_dir(root).glob("GI-*.json"))]
    if status == "active":
        issues = [x for x in issues if x["status"] in ACTIVE_STATUSES or x.get("needs_attention")]
    elif status != "all":
        if status not in STATUSES:
            msg = f"非法 status={status}"
            raise MarkerError(msg)
        issues = [x for x in issues if x["status"] == status]
    return issues[-max(1, min(limit, 1000)):]


def _print(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="", help="项目根；默认由脚本位置推断")
    sub = parser.add_subparsers(dest="command", required=True)

    report = sub.add_parser("report", help="发现总闸问题或重复事项时登记/合并")
    report.add_argument("--category", default="duplicate", choices=sorted(CATEGORIES))
    report.add_argument("--title", required=True)
    report.add_argument("--dedupe-key", default="")
    report.add_argument("--session", default="")
    report.add_argument("--source", default="manual")
    report.add_argument("--file", action="append", default=[])
    report.add_argument("--evidence", default="")
    report.add_argument("--run-id", default="")
    report.add_argument("--priority", default="normal", choices=["low", "normal", "high", "critical"])
    report.add_argument("--note", default="")

    claim = sub.add_parser("claim", help="总闸认领，防止其他对话重复处理")
    claim.add_argument("issue_id")
    claim.add_argument("--session", required=True)

    complete = sub.add_parser("complete", help="完成后必须标记，并写证据")
    complete.add_argument("issue_id")
    complete.add_argument("--session", required=True)
    complete.add_argument("--resolution", default="")
    complete.add_argument("--evidence", action="append", default=[])
    complete.add_argument("--changed-file", action="append", default=[])
    complete.add_argument("--duplicate-of", default="")

    reopen = sub.add_parser("reopen", help="确认同一事项复发后重开")
    reopen.add_argument("issue_id")
    reopen.add_argument("--session", required=True)
    reopen.add_argument("--reason", required=True)

    duplicate = sub.add_parser("duplicate", help="把重复事项关闭并关联到主事项")
    duplicate.add_argument("issue_id")
    duplicate.add_argument("--canonical-id", required=True)
    duplicate.add_argument("--session", required=True)
    duplicate.add_argument("--note", default="")

    override = sub.add_parser("override", help="用户/Ω 授权后接管他人陈旧认领（写审计）")
    override.add_argument("issue_id")
    override.add_argument("--old-session", required=True)
    override.add_argument("--new-session", required=True)
    override.add_argument("--reason", required=True)
    override.add_argument("--approved-by", required=True)

    show = sub.add_parser("show")
    show.add_argument("issue_id")

    list_cmd = sub.add_parser("list", help="默认列出活动/复发关注事项")
    list_cmd.add_argument("--status", default="active", choices=["active", "all", *sorted(STATUSES)])
    list_cmd.add_argument("--limit", type=int, default=100)

    ingest = sub.add_parser("ingest-gate", help="从 regression_gate_last_run.json 登记失败")
    ingest.add_argument("--report", required=True)
    ingest.add_argument("--session", default="gate")
    ingest.add_argument("--run-id", default="")

    recheck = sub.add_parser("recheck", help="后续真实抽查并回写结果；fail 自动 reopen")
    recheck.add_argument("issue_id")
    recheck.add_argument("--session", default="")
    recheck.add_argument("--result", required=True, choices=["pass", "fail", "blocked"])
    recheck.add_argument("--evidence", required=True)

    due = sub.add_parser("recheck-due", help="列出开工需抽查的活跃项和最近完成未复验项")
    due.add_argument("--limit", type=int, default=30)

    sub.add_parser("backfill-handoffs", help="为现有 GI 批量补生成独立交接卡")

    board = sub.add_parser("board", help="重新生成并输出看板路径")
    board.set_defaults(func="board")
    return parser


def _dispatch(root: Path, args: argparse.Namespace) -> Any:
    command = args.command
    if command == "report":
        return report_issue(
            root, category=args.category, title=args.title, dedupe_key=args.dedupe_key,
            session=args.session, source=args.source, files=args.file,
            evidence=args.evidence, run_id=args.run_id, priority=args.priority, note=args.note,
        )
    if command == "complete":
        return complete_issue(
            root, args.issue_id, session=args.session, resolution=args.resolution,
            evidence=args.evidence, changed_files=args.changed_file, duplicate_of=args.duplicate_of,
        )
    if command == "duplicate":
        return mark_duplicate(
            root, args.issue_id, canonical_id=args.canonical_id,
            session=args.session, note=args.note,
        )
    if command == "ingest-gate":
        return ingest_gate_report(root, Path(args.report), session=args.session, run_id=args.run_id)
    if command == "recheck":
        return _followup("recheck_issue")(
            root, args.issue_id, session=args.session,
            result=args.result, evidence=args.evidence,
        )
    simple = {
        "claim": lambda: claim_issue(root, args.issue_id, session=args.session),
        "override": lambda: _followup("override_issue")(
            root, args.issue_id, old_session=args.old_session,
            new_session=args.new_session, reason=args.reason, approved_by=args.approved_by,
        ),
        "reopen": lambda: reopen_issue(root, args.issue_id, session=args.session, reason=args.reason),
        "show": lambda: load_issue(root, args.issue_id),
        "list": lambda: list_issues(root, status=args.status, limit=args.limit),
        "recheck-due": lambda: _followup("recheck_due")(root, limit=args.limit),
        "backfill-handoffs": lambda: backfill_handoffs(root),
        "board": lambda: _board_result(root),
    }
    handler = simple.get(command)
    if handler is not None:
        return handler()
    msg = f"未知命令: {command}"
    raise MarkerError(msg)


def _board_result(root: Path) -> dict[str, str]:
    with issue_lock(root):
        _write_board(root)
    return {"board": str(board_path(root))}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    try:
        _print(_dispatch(root, args))
        return 0
    except MarkerError as exc:
        print(f"GATE-MARKER-ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
