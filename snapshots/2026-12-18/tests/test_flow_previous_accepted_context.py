"""Flow 跨批次必须携带 accepted 上章锚点，旧状态卡不得冒充已核实事实。"""
from __future__ import annotations

import hashlib
import json

from core.verified_previous_context import verified_previous_block


def _accepted_project(tmp_path, *, with_state=True):
    directory = tmp_path / "02_章节" / "第002章"
    (directory / "system").mkdir(parents=True)
    body = "沈砚秋没有离开，刑警仍站在门口。她把芯片放进屏蔽盒，等待对方先开口。"
    (directory / "正文.md").write_text(body, encoding="utf-8")
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    (directory / "chapter_002.json").write_text(json.dumps({
        "content_hash": digest, "summary": "",
    }), encoding="utf-8")
    if with_state:
        (directory / "system" / "state.json").write_text(json.dumps({
            "accepted_hash": digest, "source_status": "accepted_ai",
        }), encoding="utf-8")
    return body


def test_flow_requires_accepted_state_not_just_matching_chapter_json(tmp_path):
    _accepted_project(tmp_path, with_state=False)
    block = verified_previous_block(
        {"last_chapter_ending": "旧状态卡线索"},
        project_dir=str(tmp_path), previous=2, require_state=True,
    )
    assert "accepted hash 已校验" not in block
    assert "待核线索" in block


def test_flow_session_appends_accepted_context_to_previous_prompt(tmp_path):
    from core.plot_flow_session import PlotFlowSession

    _accepted_project(tmp_path)
    session = object.__new__(PlotFlowSession)
    session._start = 3
    session._task_plan = {"project_dir": str(tmp_path)}
    session._prev_context = "【上一弧尾状态卡（跨批次线索·未逐项核验）】"

    session._inject_accepted_previous_context({"last_chapter": 2})

    assert "刑警仍站在门口" in session._prev_context
    assert "场景承接" in session._prev_context or "在场人物" in session._prev_context


def test_confirmed_adjacent_scene_break_reaches_rewrite_prompt_with_evidence():
    from types import SimpleNamespace

    from core.chapter_quality_gateway import ChapterQualityGateway

    inspection = {
        "score": 92, "issues": ["相邻章承接断裂：上章刑警仍在场，本章直接独处"],
        "mechanical_issues": ["相邻章承接断裂：上章刑警仍在场，本章直接独处"],
        "checks": {"adjacent_continuity": {
            "evaluation_status": "completed", "passed": False,
            "findings": [{
                "issue": "未交代刑警离开或转场",
                "previous_quote": "刑警把枪对准她",
                "current_quote": "工作室里只剩仪器声",
                "suggestion": "补明刑警离开、主角脱身或时间/视角转场",
            }],
        }},
    }
    gateway = object.__new__(ChapterQualityGateway)
    gateway.chapter = 2
    gateway._feedback = lambda _inspection, _score: "控制器反馈：修正场景断裂"

    guide = gateway._rewrite_guide(inspection, SimpleNamespace(score=92), False, "旧稿")

    text = guide["rewrite_feedback"]
    assert "控制器反馈" in text
    assert "相邻章承接断裂" in text
    assert "刑警" in text and "转场" in text


def test_flow_accepted_body_and_scene_contract_are_injected_together(tmp_path):
    from core.scene_continuity_contract import render_scene_continuation_contract

    _accepted_project(tmp_path)
    block = verified_previous_block(
        {}, project_dir=str(tmp_path), previous=2, require_state=True,
    )
    contract = render_scene_continuation_contract(3)
    assert "刑警仍站在门口" in block
    assert "人物位置" in contract or "在场" in contract
