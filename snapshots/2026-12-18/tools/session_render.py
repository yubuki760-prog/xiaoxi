"""CURRENT Markdown 分栏渲染；与 JSON 同源，不读业务正文。

体积纪律：CURRENT.md 是「导航摘要」不是状态转储——claims 按会话聚合，
长期无心跳会话折叠为计数行，明细一律走 `status --json`。
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

BLOCKED_ARCHIVE_DAYS = 2
ACTIVE_STALE_HOURS = 24
CLAIM_SAMPLE_LIMIT = 3
ARCHIVED_NAME_LIMIT = 5


def _md(value: Any) -> str:
    """将不可信台账文本转为单行 Markdown，避免破坏表格或伪造列表。"""
    text = str(value if value is not None else "—")
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>") \
        .replace("|", "\\|")


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(UTC)


def _folded_session(session: dict[str, Any], now: datetime) -> bool:
    """长期无心跳则折叠展示；只影响展示，不改变 status、不释放 claim、不判死。"""
    stamp = _parse_ts(session.get("last_heartbeat_at"))
    if stamp is None:
        return False
    age = now - stamp
    status = session.get("status")
    if status == "blocked_external":
        return age >= timedelta(days=BLOCKED_ARCHIVE_DAYS)
    if status == "active":
        return age >= timedelta(hours=ACTIVE_STALE_HOURS)
    return False


def _partition_sessions(sessions: list[dict[str, Any]], terminal: set[str],
                        now: datetime) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    active = [item for item in sessions if item.get("status") not in terminal]
    return ([item for item in active if not _folded_session(item, now)],
            [item for item in active if _folded_session(item, now)])


def _brief(lines: list[str], payload: dict[str, Any], terminal: set[str],
           now: datetime) -> None:
    """文件头部机器可读摘要块：新会话只读这段即可判断全局状态。"""
    live, folded = _partition_sessions(payload["sessions"], terminal, now)
    claims = payload["claims"]
    claim_sessions = len({str(claim.get("session_id")) for claim in claims})
    lines += [
        "> **摘要（新会话只读这段，明细用命令查）**",
        f"> 活跃会话 {len(live)} · 停摆折叠 {len(folded)} · "
        f"claims {len(claims)}（{claim_sessions} 会话） · 冲突/异常 {len(payload.get('issues', []))}",
        "> 权威明细：`python tools/sessionctl.py status --json`；定位自己：`status` 按 task/启动时间辨认 session；续跑读 `test_output/断点_<任务>_latest.md`。",
        "> 读法：只读本摘要块即可判断全局状态；明细用命令查或 rg 定位，禁止整读本文件。",
        "",
    ]


def _documents(lines: list[str], documents: dict[str, Any]) -> None:
    lines += ["## 1. 当前权威任务与文档", "",
              "| task_id | spec | tasks | handoff |", "| --- | --- | --- | --- |"]
    if not documents:
        lines.append("| 未绑定 | 使用任务指定文档 | — | — |")
    for task, doc in sorted(documents.items()):
        lines.append(
            f"| {_md(task)} | {_md(doc.get('current_spec', '—'))} "
            f"| {_md(doc.get('current_tasks', '—'))} "
            f"| {_md(doc.get('current_handoff', '—'))} |"
        )
    lines.append("")


def _sessions(lines: list[str], sessions: list[dict[str, Any]], terminal: set[str],
              now: datetime) -> None:
    lines += ["## 2. 会话与下一步", ""]
    live, folded = _partition_sessions(sessions, terminal, now)
    if not live and not folded:
        lines.append("- 无活动会话；新代码任务执行 `sessionctl start`。")
    for session in live:
        stale = " · **stale_pending_review（不自动抢占）**" if session.get("stale") else ""
        lines.append(f"- `{_md(session['session_id'])}` [{_md(session.get('status'))}] "
                     f"task={_md(session.get('task_id'))} · {_md(session.get('next_action', '—'))}{stale}")
    if folded:
        names = "、".join(f"`{_md(item.get('session_id'))}`"
                         for item in folded[:ARCHIVED_NAME_LIMIT])
        lines.append(
            f"- **已停摆折叠（blocked_external 超 {BLOCKED_ARCHIVE_DAYS} 天 / active 超 "
            f"{ACTIVE_STALE_HOURS} 小时无心跳）**：{len(folded)} 个 · {names}；"
            f"续跑前先 `sessionctl status --all` 核对并显式 recover，勿直接抢占。"
        )
    lines.append("")


def _claims(lines: list[str], claims: list[dict[str, Any]]) -> None:
    lines += ["## 3. 当前 claims 与共享资产", ""]
    if not claims:
        lines += ["- 无活动普通 claim；共享基线仍由 Ω/指定整合者登记。", ""]
        return
    grouped: dict[str, list[dict[str, Any]]] = {}
    for claim in claims:
        grouped.setdefault(str(claim.get("session_id")), []).append(claim)
    for session_id, items in sorted(grouped.items()):
        sample = "、".join(f"`{_md(item.get('path'))}`"
                          for item in items[:CLAIM_SAMPLE_LIMIT])
        suffix = f" 等 {len(items)} 项" if len(items) > CLAIM_SAMPLE_LIMIT else ""
        lines.append(f"- `{_md(session_id)}` · {len(items)} claims · {sample}{suffix}")
    lines += ["", "> claims 明细按会话查：`python tools/sessionctl.py status --json`。", ""]


def _issues(lines: list[str], issues: list[dict[str, Any]]) -> None:
    lines += ["## 4. 冲突 / unknown / 外部施工", ""]
    if not issues:
        lines.append("- 无。")
    for issue in issues:
        lines.append(f"- **{_md(issue['type'])}** {_md(json.dumps(issue, ensure_ascii=False))}")
    lines.append("")


def _finished(lines: list[str], sessions: list[dict[str, Any]], terminal: set[str]) -> None:
    lines += ["## 5. 最近完成会话", ""]
    finished = [item for item in sessions if item.get("status") in terminal][-8:]
    if not finished:
        lines.append("- 暂无。")
    for session in finished:
        lines.append(f"- `{_md(session['session_id'])}` [{_md(session.get('status'))}] "
                     f"{_md(session.get('next_action', ''))}")
    lines.append("")


def render_markdown(payload: dict[str, Any], terminal: set[str]) -> str:
    now = datetime.now(UTC)
    lines = [
        "# CURRENT · 会话协调与防漂移", "",
        f"> generated_at: {payload['generated_at']}",
        f"> revision: {payload['revision']} · provisional=false",
        "> 只导航，不复制 Spec 正文；由 sessionctl 生成，禁止多人共写。", "",
    ]
    _brief(lines, payload, terminal, now)
    priorities = payload.get("priorities", [])
    if priorities:
        lines += ["> **全局最高优先级（其他会话受管写入阻断）**"]
        for decision in priorities:
            lines.append(
                f"> `{_md(decision['decision_id'])}` "
                f"owner={_md(decision.get('owner_session') or '未指定')} "
                f"到期={_md(decision.get('expires_at') or '未设置')} "
                f"· {_md(decision.get('summary', ''))}"
            )
        lines.append("")
    _documents(lines, payload.get("documents", {}))
    _sessions(lines, payload["sessions"], terminal, now)
    _claims(lines, payload["claims"])
    _issues(lines, payload["issues"])
    _finished(lines, payload["sessions"], terminal)
    lines += ["## 6. 新会话第一动作", "",
              "1. 只读本文件头部摘要块；需要明细时运行 `python tools/sessionctl.py status`，禁止整读本文件。",
              "2. 普通会话只 start/finish；并行、接管、共享资产才 claim/reconcile/override。",
              "3. 改变 AC、范围、默认行为、架构方向或顺序时，由用户/Ω 追加 decision。", "",
              "## 7. 已废止入口", "",
              "- 不把最近两份全局 ledger 快照当本会话 diff；使用本会话 base_snapshot。",
              "- 不按 mtime/文件名“最终版”转移文档权威；不自动判死、抢锁、杀进程或合并。",
              "- 不共写 CURRENT/session 总表；旧交接与 AGENTS.md 39–50 条冲突时以规则为准。", ""]
    return "\n".join(lines)
