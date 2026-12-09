"""CURRENT Markdown 分栏渲染；与 JSON 同源，不读业务正文。"""
from __future__ import annotations

import json
from typing import Any


def _documents(lines: list[str], documents: dict[str, Any]) -> None:
    lines += ["## 1. 当前权威任务与文档", "",
              "| task_id | spec | tasks | handoff |", "| --- | --- | --- | --- |"]
    if not documents:
        lines.append("| 未绑定 | 使用任务指定文档 | — | — |")
    for task, doc in sorted(documents.items()):
        lines.append(f"| {task} | {doc.get('current_spec', '—')} | {doc.get('current_tasks', '—')} "
                     f"| {doc.get('current_handoff', '—')} |")
    lines.append("")


def _sessions(lines: list[str], sessions: list[dict[str, Any]], terminal: set[str]) -> None:
    lines += ["## 2. 会话与下一步", ""]
    active = [item for item in sessions if item.get("status") not in terminal]
    if not active:
        lines.append("- 无活动会话；新代码任务执行 `sessionctl start`。")
    for session in active:
        stale = " · **stale_pending_review（不自动抢占）**" if session.get("stale") else ""
        lines.append(f"- `{session['session_id']}` [{session.get('status')}] "
                     f"task={session.get('task_id')} · {session.get('next_action', '—')}{stale}")
    lines.append("")


def _claims(lines: list[str], claims: list[dict[str, Any]]) -> None:
    lines += ["## 3. 当前 claims 与共享资产", ""]
    if not claims:
        lines.append("- 无活动普通 claim；共享基线仍由 Ω/指定整合者登记。")
    for claim in claims:
        lines.append(f"- `{claim['path']}` · {claim['session_id']} · generation={claim['generation']}")
    lines.append("")


def _issues(lines: list[str], issues: list[dict[str, Any]]) -> None:
    lines += ["## 4. 冲突 / unknown / 外部施工", ""]
    if not issues:
        lines.append("- 无。")
    for issue in issues:
        lines.append(f"- **{issue['type']}** {json.dumps(issue, ensure_ascii=False)}")
    lines.append("")


def _finished(lines: list[str], sessions: list[dict[str, Any]], terminal: set[str]) -> None:
    lines += ["## 5. 最近完成会话", ""]
    finished = [item for item in sessions if item.get("status") in terminal][-8:]
    if not finished:
        lines.append("- 暂无。")
    for session in finished:
        lines.append(f"- `{session['session_id']}` [{session['status']}] {session.get('next_action', '')}")
    lines.append("")


def render_markdown(payload: dict[str, Any], terminal: set[str]) -> str:
    lines = [
        "# CURRENT · 会话协调与防漂移", "",
        f"> generated_at: {payload['generated_at']}",
        f"> revision: {payload['revision']} · provisional=false",
        "> 只导航，不复制 Spec 正文；由 sessionctl 生成，禁止多人共写。", "",
    ]
    priorities = payload.get("priorities", [])
    if priorities:
        lines += ["> **全局最高优先级（其他会话受管写入阻断）**"]
        for decision in priorities:
            lines.append(
                f"> `{decision['decision_id']}` owner={decision.get('owner_session') or '未指定'} "
                f"到期={decision.get('expires_at') or '未设置'} · {decision.get('summary', '')}"
            )
        lines.append("")
    _documents(lines, payload.get("documents", {}))
    _sessions(lines, payload["sessions"], terminal)
    _claims(lines, payload["claims"])
    _issues(lines, payload["issues"])
    _finished(lines, payload["sessions"], terminal)
    lines += ["## 6. 新会话第一动作", "",
              "1. 读本文件与 current tasks；运行 `python tools/sessionctl.py status`。",
              "2. 普通会话只 start/finish；并行、接管、共享资产才 claim/reconcile/override。",
              "3. 改变 AC、范围、默认行为、架构方向或顺序时，由用户/Ω 追加 decision。", "",
              "## 7. 已废止入口", "",
              "- 不把最近两份全局 ledger 快照当本会话 diff；使用本会话 base_snapshot。",
              "- 不按 mtime/文件名“最终版”转移文档权威；不自动判死、抢锁、杀进程或合并。",
              "- 不共写 CURRENT/session 总表；旧交接与 AGENTS.md 39–50 条冲突时以规则为准。", ""]
    return "\n".join(lines)
