"""GI 独立交接卡渲染；仅依赖标准库，不改变 GI 权威 JSON。"""
from __future__ import annotations

from pathlib import Path
from typing import Any


def handoff_dir(issues_dir: Path) -> Path:
    return Path(issues_dir) / "handoffs"


def handoff_path(issues_dir: Path, issue_id: str) -> Path:
    return handoff_dir(issues_dir) / f"{issue_id}.md"


def _bullets(items: Any, empty: str = "待补充") -> list[str]:
    if isinstance(items, str):
        items = [items]
    values = [str(x).strip() for x in (items or []) if str(x).strip()]
    if not values:
        return [f"- {empty}"]
    return [f"- {value[:4000]}" for value in values[-12:]]


def apply_recheck(issue: dict[str, Any], *, session: str, result: str, evidence: str, at: str) -> None:
    """把一次真实抽查写入 issue；fail 撤销完成态，blocked 保留关注。"""
    record = {"at": at, "session": session or "unknown", "result": result,
              "evidence": evidence[:4000]}
    issue.setdefault("rechecks", []).append(record)
    issue["last_recheck_at"] = at
    issue["last_recheck_result"] = result
    if result == "fail":
        issue["recurrence_count"] = int(issue.get("recurrence_count", 0)) + 1
        issue["needs_attention"] = True
        if issue["status"] in {"completed", "cancelled"}:
            issue["status"] = "open"
            issue["owner_session"] = ""
            issue["resolution"] = None
            issue["completed_at"] = None
            issue["completed_by"] = ""
            issue["reopened_at"] = at
            issue["reopen_reason"] = f"后续复验失败：{evidence[:4000]}"
    elif result == "blocked":
        issue["needs_attention"] = True
    else:
        issue["needs_attention"] = False


def _fill_from_completed(
    selected: list[dict[str, Any]], completed: list[dict[str, Any]], limit: int,
) -> list[dict[str, Any]]:
    if len(selected) >= limit:
        return selected
    known = {x["issue_id"] for x in selected}
    selected.extend(x for x in completed if x["issue_id"] not in known)
    return selected[:limit]


def select_recheck_due(issues: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """活跃项与最近完成项都保留名额，防止 90+ 活跃单淹没已完成抽查。"""
    active = [x for x in issues if x.get("status") in {"open", "in_progress"} or x.get("needs_attention")]
    completed = [x for x in issues if x.get("status") == "completed" and not x.get("last_recheck_at")]
    completed.sort(key=lambda x: x.get("completed_at", ""), reverse=True)
    quota = min(len(completed), max(5, limit // 3))
    recent = completed[:quota]
    selected = active[:max(0, limit - len(recent))] + recent
    return _fill_from_completed(selected, completed, limit)


def _md(value: Any, limit: int) -> str:
    return str(value or "").replace("|", "\\|")[:limit]


def due_entries(issues: list[dict[str, Any]], issues_dir: Path) -> list[dict[str, Any]]:
    return [{
        "issue_id": x["issue_id"], "status": x.get("status"),
        "priority": x.get("priority"), "title": x.get("title"),
        "owner_session": x.get("owner_session", ""),
        "needs_attention": x.get("needs_attention", False),
        "last_recheck_result": x.get("last_recheck_result", ""),
        "handoff_path": str(handoff_path(issues_dir, x["issue_id"])),
        "files": x.get("files", []),
    } for x in issues]


def _active_board_row(x: dict[str, Any]) -> str:
    return (
        f"| {x['issue_id']} | {x['status']} | {'是' if x.get('needs_attention') else '否'} | "
        f"{x.get('category', '')} | {_md(x.get('title'), 110)} | "
        f"{x.get('owner_session') or '—'} | {x.get('occurrence_count', 1)} | {x.get('updated_at', '')} |"
    )


def _completed_board_row(issue: dict[str, Any]) -> str:
    resolution = issue.get("resolution") or {}
    summary = resolution.get("duplicate_of") or resolution.get("summary") or ""
    return (
        f"| {issue['issue_id']} | {issue.get('completed_at', '')} | "
        f"{_md(issue.get('title'), 90)} | "
        f"{issue.get('completed_by') or '—'} | {_md(summary, 140)} |"
    )


def _board_summary(issues: list[dict[str, Any]], now: str) -> str:
    active_count = sum(x.get("status") in {"open", "in_progress"} for x in issues)
    completed_count = sum(x.get("status") == "completed" for x in issues)
    return f"> 更新时间：{now}｜活动 {active_count}｜已完成 {completed_count}｜全部 {len(issues)}"


def render_board(issues: list[dict[str, Any]], now: str) -> str:
    active = [x for x in issues if x.get("status") in {"open", "in_progress"} or x.get("needs_attention")]
    active_rows = (
        [_active_board_row(x) for x in active]
        if active else ["| — | — | — | — | 暂无 | — | — | — |"]
    )
    completed = sorted(
        (x for x in issues if x.get("status") == "completed"),
        key=lambda x: x.get("completed_at", ""), reverse=True,
    )[:30]
    completed_rows = [_completed_board_row(issue) for issue in completed]
    lines = [
        "# 总闸与重复事项看板", "",
        "> 由 `tools/gate_issue_marker.py` 自动生成；其他对话可直接重读。",
        "> 不要手工改状态；使用 report/claim/complete/reopen/recheck。",
        _board_summary(issues, now),
        "", "## 需要处理/关注", "",
        "| ID | 状态 | 关注 | 类别 | 标题 | 认领者 | 次数 | 更新时间 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        *active_rows,
        "", "## 最近完成（最多 30 条）", "",
        "| ID | 完成时间 | 标题 | 处理者 | 结论/重复指向 |",
        "| --- | --- | --- | --- | --- |",
        *(completed_rows or ["| — | — | 暂无 | — | — |"]),
        "", "独立交接卡：`test_output/gate_issues/handoffs/<GI-ID>.md`；开工运行 `recheck-due`。",
        "",
    ]
    return "\n".join(lines)


def _recheck_state(status: str) -> str:
    if status == "completed":
        return "已完成，待后续检测抽查"
    if status in {"open", "in_progress"}:
        return "待修复或待复验"
    return status


def _resolution_lines(resolution: dict[str, Any]) -> list[str]:
    if not resolution:
        return []
    return [
        "", "## 修复结论与完成证据",
        f"- 结论：{resolution.get('summary') or resolution.get('duplicate_of') or '未填写'}",
        "### 验证证据",
        *_bullets(resolution.get("evidence"), "没有验证证据，不得视为已修复"),
        "### 实际改动文件",
        *_bullets(resolution.get("changed_files"), "未登记 changed_files；必须用 change_ledger 对账"),
    ]


def _recurrence_lines(recurrence: dict[str, Any]) -> list[str]:
    if not recurrence:
        return []
    return [
        "", "## 复发信息",
        f"- 时间：{recurrence.get('at', '')}｜会话：{recurrence.get('session', '')}｜run：{recurrence.get('run_id', '')}",
        *_bullets(recurrence.get("evidence"), "复发证据待补充"),
    ]


def _recheck_lines(rechecks: list[dict[str, Any]]) -> list[str]:
    if not rechecks:
        return []
    return [
        "", "## 后续抽查记录",
        *(
            f"- **{str(item.get('result', '')).upper()}**｜{item.get('at', '')}｜"
            f"{item.get('session', '')}：{item.get('evidence', '')[:2000]}"
            for item in rechecks[-10:]
        ),
    ]


def render_handoff(issue: dict[str, Any]) -> str:
    """生成可供新会话直接接手的事实卡；缺失信息明确标待补充。"""
    resolution = issue.get("resolution") or {}
    recurrence = issue.get("recurrence") or {}
    rechecks = issue.get("rechecks") or []
    owner = issue.get("owner_session") or "未认领"
    status = issue.get("status", "")
    recheck_state = _recheck_state(status)

    lines = [
        f"# 交接卡 · {issue.get('issue_id')}",
        "",
        f"- 标题：{issue.get('title', '')}",
        f"- 状态：**{status}**｜优先级：{issue.get('priority', '')}｜类别：{issue.get('category', '')}",
        f"- owner：{owner}｜创建：{issue.get('created_at', '')}｜更新：{issue.get('updated_at', '')}",
        f"- 去重键：`{issue.get('dedupe_key') or '未提供'}`",
        f"- 复验状态：{recheck_state}",
        "- 读法（索引先行）：先读本卡头部（标题～恢复动作）即可履职，证据/明细按需读节，禁止整读长卡。",
        "- 恢复动作：先读本卡与对应 GI JSON；只读核对 active claims 和最新源码，不沿用旧结论。",
        "",
        "## 影响文件 / 锁与冲突",
        *_bullets(issue.get("files"), "未记录文件；先依据证据定位，禁止直接编辑"),
        "- 锁状态需实时运行 `python tools/pre_edit_check.py <file> --session <当前会话>`；他人 active claim 不得抢占。",
        "",
        "## 复现、报错与原始证据",
        *_bullets(issue.get("evidence"), "待补充真实复现证据"),
    ]
    if issue.get("notes"):
        lines.extend(["", "## 补充记录", *_bullets(issue.get("notes"))])
    lines.extend(_recurrence_lines(recurrence))
    if resolution:
        lines.extend([
            "", "## 修复处理",
            f"- 处理人：{issue.get('completed_by', '')}｜完成时间：{issue.get('completed_at', '')}",
        ])
    lines.extend(_resolution_lines(resolution))
    lines.extend(_recheck_lines(rechecks))
    lines.extend([
        "", "## 下一步与完成标准",
        "- [ ] 核对当前源码 hash、active claims 与本卡证据是否仍适用。",
        "- [ ] 按原始真实入口复现；修复遵循 RED→GREEN、备份和体积守卫。",
        "- [ ] 回写 `complete --resolution ... --evidence ... --changed-file ...`；外部阻塞保持 open 并注明 blocked_external。",
        "- [ ] 后续检测运行 `recheck <GI> --result pass|fail|blocked --evidence ...`；fail 会自动 reopen。",
        "",
    ])
    return "\n".join(lines)
