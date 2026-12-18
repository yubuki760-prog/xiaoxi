"""Verified previous context exact paragraph regression tests moved unchanged"""

from __future__ import annotations

import hashlib
import json

from core.verified_previous_context import verified_previous_block


def test_actual_summary_also_keeps_exact_last_paragraph_for_scene_state(tmp_path):
    directory = tmp_path / "02_章节" / "第002章"
    body = (
        "她把培养皿推到桌角，试图用报纸遮住蓝光。\n\n"
        "门被猛地撞开了。\n\n"
        "防暴队员举着盾牌冲入，手电照住她的脸。"
        "中年调查员随后跨过门槛，命令她不许销毁证据。\n\n"
        "门外沉默了几秒，随后传来更密集的撞击声。她知道风暴才刚刚开始。"
    )
    (directory / "system").mkdir(parents=True)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    (directory / "正文.md").write_text(body, encoding="utf-8")
    (directory / "chapter_002.json").write_text(json.dumps({
        "content_hash": digest,
        "summary_status": "actual_chapter_summary",
        "summary_provenance": "actual_chapter_summary",
        "summary": "她试图遮住培养皿；门被撞开，调查员进入室内。",
    }), encoding="utf-8")
    (directory / "system" / "state.json").write_text(json.dumps({
        "accepted_hash": digest, "source_status": "accepted_ai",
    }), encoding="utf-8")

    block = verified_previous_block(
        {}, project_dir=str(tmp_path), previous=2, require_state=True,
    )
    assert "已核对 hash 的实际摘要" in block
    assert "门被猛地撞开了" in block
    assert "中年调查员随后跨过门槛" in block
    assert "不得让门在没有重置/时间倒回的情况下再次被撞开" in block


def test_breach_paragraph_includes_following_entry_action(tmp_path):
    directory = tmp_path / "02_章节" / "第002章"
    body = (
        "门被猛地撞开了。\n\n"
        "防暴队员举着盾牌冲入，手电照住她的脸。"
        "中年调查员随后跨过门槛，命令她不许销毁证据。\n\n"
        "她知道风暴才刚刚开始。"
    )
    (directory / "system").mkdir(parents=True)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    (directory / "正文.md").write_text(body, encoding="utf-8")
    (directory / "chapter_002.json").write_text(json.dumps({
        "content_hash": digest, "summary": "",
    }), encoding="utf-8")
    (directory / "system" / "state.json").write_text(json.dumps({
        "accepted_hash": digest, "source_status": "accepted_ai",
    }), encoding="utf-8")
    block = verified_previous_block({}, project_dir=str(tmp_path), previous=2, require_state=True)
    assert "门被猛地撞开了" in block
    assert "防暴队员举着盾牌冲入" in block
    assert "中年调查员随后跨过门槛" in block
