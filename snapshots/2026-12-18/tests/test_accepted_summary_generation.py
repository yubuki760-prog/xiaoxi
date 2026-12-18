"""accepted 摘要必须来自真实概括；LLM 失败或照抄正文时保持待重建。"""
from __future__ import annotations

import hashlib
import json

from core.chapter_accepted_summary import (
    existing_accepted_summary,
    generate_accepted_summary,
)

BODY = (
    "沈砚秋把损坏的芯片放到灯下，发现触点上留着与旧案照片相同的刻痕。"
    "她没有立刻联系委托人，而是先查了维修记录，确认这枚芯片曾在案发当晚被人取走。"
    "门外传来脚步声，她关掉台灯，将照片和记录分别藏进两个屏蔽盒。"
) * 2


def test_real_summary_is_accepted_with_provenance():
    summary = "沈砚秋检查芯片时发现与旧案一致的刻痕，随后从维修记录确认芯片曾在案发当晚被取走。"
    result = generate_accepted_summary(
        BODY, chapter=1,
        llm_call=lambda **_kwargs: {"success": True, "content": json.dumps({"summary": summary}, ensure_ascii=False)},
    )
    assert result["status"] == "actual_chapter_summary"
    assert result["summary"] == summary


def test_llm_failure_does_not_fabricate_prefix_summary():
    result = generate_accepted_summary(
        BODY, chapter=1, llm_call=lambda **_kwargs: {"success": False, "content": ""},
    )
    assert result["summary"] == ""
    assert result["status"] == "missing_pending_rebuild"


def test_copied_body_summary_is_rejected():
    copied = BODY[:180]
    result = generate_accepted_summary(
        BODY, chapter=1,
        llm_call=lambda **_kwargs: {"success": True, "content": json.dumps({"summary": copied}, ensure_ascii=False)},
    )
    assert result["summary"] == ""
    assert result["status"] == "content_excerpt_pending_rebuild"


def test_existing_summary_requires_matching_hash_and_not_excerpt(tmp_path):
    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    summary = "沈砚秋从芯片刻痕和维修记录追到案发当晚的取走记录，并在有人靠近时藏起证据。"
    (chapter_dir / "chapter_001.json").write_text(json.dumps({
        "content_hash": hashlib.sha256(BODY.encode("utf-8")).hexdigest(),
        "summary": summary, "summary_status": "actual_chapter_summary",
    }, ensure_ascii=False), encoding="utf-8")
    assert existing_accepted_summary(str(tmp_path), 1, BODY) == summary
    assert existing_accepted_summary(str(tmp_path), 1, BODY + "新的变化") == ""
