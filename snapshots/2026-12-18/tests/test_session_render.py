"""CURRENT Markdown 渲染必须保留表格/列表结构，且不改变 JSON 原始值。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tools import session_render


def _payload() -> dict:
    return {
        "generated_at": "2026-12-12T00:00:00+08:00",
        "revision": 1,
        "documents": {
            "task|break": {
                "current_spec": "docs/spec.md\n| forged |",
                "current_tasks": "tasks.md",
                "current_handoff": "handoff.md",
            },
        },
        "sessions": [{
            "session_id": "session-a",
            "status": "active",
            "task_id": "task|break",
            "next_action": "第一行\n| 伪造列 | 第二列 |",
        }],
        "claims": [{
            "path": "core/a.py|forged",
            "session_id": "session-a",
            "generation": 1,
        }],
        "issues": [],
        "priorities": [{
            "decision_id": "D-1",
            "owner_session": "user|omega",
            "expires_at": "",
            "summary": "口径\n新行",
        }],
    }


def test_markdown_escapes_table_pipes_and_newlines():
    payload = _payload()

    text = session_render.render_markdown(payload, {"done"})

    assert "task\\|break" in text
    assert "docs/spec.md<br>\\| forged \\|" in text
    assert "第一行<br>\\| 伪造列 \\| 第二列 \\|" in text
    assert "core/a.py\\|forged" in text
    assert "owner=user\\|omega" in text
    assert "口径<br>新行" in text
    assert "| 伪造列 | 第二列 |" not in text


def test_markdown_does_not_mutate_payload_values():
    payload = _payload()
    original_next = payload["sessions"][0]["next_action"]

    session_render.render_markdown(payload, {"done"})

    assert payload["sessions"][0]["next_action"] == original_next


def test_claims_aggregated_per_session():
    """claims 必须按会话聚合成一行，避免全量路径把 CURRENT.md 撑到几十 KB。"""
    payload = _payload()
    payload["claims"] = [
        {"path": f"core/mod_{i}.py", "session_id": "session-a", "generation": i}
        for i in range(6)
    ] + [{"path": "tests/only.py", "session_id": "session-b", "generation": 1}]

    text = session_render.render_markdown(payload, {"done"})

    assert text.count("`session-a` · 6 claims") == 1
    assert text.count("`session-b` · 1 claims") == 1
    assert "等 6 项" in text
    # 只展示最多 3 个示例路径，第 4 个起折叠为计数
    assert "`core/mod_0.py`" in text
    assert "core/mod_3.py" not in text


def test_long_blocked_sessions_collapsed():
    """长期无心跳的会话折叠为计数行，不逐条占用开局读取量。"""
    payload = _payload()
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    fresh = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    payload["sessions"] = [
        {"session_id": "old-1", "status": "blocked_external", "task_id": "t1",
         "next_action": "停摆叙事一", "last_heartbeat_at": old},
        {"session_id": "old-2", "status": "blocked_external", "task_id": "t2",
         "next_action": "停摆叙事二", "last_heartbeat_at": old},
        {"session_id": "live-1", "status": "active", "task_id": "t3",
         "next_action": "进行中", "last_heartbeat_at": fresh},
    ]

    text = session_render.render_markdown(payload, {"done"})

    assert "`live-1`" in text and "进行中" in text
    assert "停摆叙事二" not in text
    assert "已停摆折叠" in text
    assert "`old-1`" in text and "`old-2`" in text


def test_brief_block_precedes_sections():
    """文件头部必须有机器可读摘要块，新会话只读头部即可判断全局状态。"""
    payload = _payload()

    text = session_render.render_markdown(payload, {"done"})

    head = text.split("## 1.")[0]
    assert "摘要" in head
    assert "活跃会话 1" in head
    assert "claims 1（1 会话）" in head
    assert "status --json" in head
    assert "读法" in head
    assert len([line for line in head.splitlines() if line.strip()]) <= 10
