"""章尾已有具体发现/动作时，不再机械要求开放钩子。"""
from __future__ import annotations

from core.audit_evidence_locator import content_hash
from core.audit_finding_evidence import attach_finding_evidence
from core.book_final_audit import (
    _ending_audit,
    _opening_audit,
    _run_chapter_endings_audit,
    run_project_audit,
)


def test_finale_with_new_discovery_and_message_is_not_missing_hook():
    ending = (
        "他翻开旧资料盒，取出一份断档功法记录。纸上写着共振图谱，"
        "凹陷的间距和帧数与他之前的异常曲线完全重合。"
        "他把残卷夹进文件夹，掏出手机给周启明发消息：明天带数据来，有个东西给你看。"
    )
    hook_type, finding = _ending_audit({"number": 20, "content": ending}, [])
    assert hook_type == "concrete_progress"
    assert finding is None


def test_new_threat_message_is_concrete_chapter_hook():
    ending = "他走到后门口，手机震了一下。陌生号码发来三个字：别查了。他停下脚步，把短信截图存进加密盘。"
    hook_type, finding = _ending_audit({"number": 8, "content": ending}, [])
    assert hook_type == "concrete_progress"
    assert finding is None


def test_generic_empty_ending_still_gets_review_notice():
    ending = "他看着窗外，等待着命运的答案。一切才刚刚开始。"
    hook_type, finding = _ending_audit({"number": 5, "content": ending}, [])
    assert hook_type == "无"
    assert finding is not None
    assert finding["severity"] == "info"


class _LowOpeningDetector:
    @staticmethod
    def detect(_text):
        return {"hook_score": 40, "has_hook": False, "issues": ["冲突介入较慢"]}


def test_opening_and_ending_heuristics_keep_locatable_current_text_evidence():
    opening = "他看着窗外，等待命运的答案。"
    ending = "一切才刚刚开始。"
    body = opening + "\n\n" + "中间章节内容。" * 20 + "\n\n" + ending
    chapter = {"number": 5, "content": body, "content_hash": content_hash(body)}

    _, opening_finding = _opening_audit(chapter, _LowOpeningDetector)
    _, ending_finding = _ending_audit(chapter, [])
    assert opening_finding is not None and ending_finding is not None

    rows = [chapter]
    opening_finding = attach_finding_evidence(opening_finding, rows)
    ending_finding = attach_finding_evidence(ending_finding, rows)

    for finding, quote in ((opening_finding, opening), (ending_finding, ending)):
        assert quote in finding["quote"]
        assert finding["source_hash"] == chapter["content_hash"]
        assert finding["evidence_locatable"] is True
        assert finding["unlocatable_evidence"] is False
        assert body[finding["char_start"]:finding["char_end"]] == finding["quote"]


def test_project_audit_attaches_evidence_through_real_result_payload(tmp_path):
    body = "他看着窗外，等待命运的答案。\n\n" + "过场内容。" * 30 + "\n\n一切才刚刚开始。"
    chapters = [{"number": 1, "content": body, "content_hash": content_hash(body)}]

    result = run_project_audit(
        tmp_path,
        chapters=chapters,
        handlers={"chapter_endings": lambda: _run_chapter_endings_audit(chapters)},
        chapter_loader=lambda _path: (chapters, []),
    )
    payload = result.as_dict()
    findings = payload["checks"]["chapter_endings"]["findings"]
    assert findings
    assert all(item.get("evidence_locatable") is True for item in findings)
    assert all(item.get("source_hash") == chapters[0]["content_hash"] for item in findings)


def test_ledger_finding_without_quote_is_explicitly_not_text_located():
    finding = {"chapter": 19, "type": "forgotten_plotline", "issue": "伏笔逾期"}
    enriched = attach_finding_evidence(finding, [{"number": 19, "content": "正文"}])
    assert enriched["evidence_locatable"] is False
    assert enriched["unlocatable_evidence"] is True
    assert enriched["evidence_source"] == "ledger"
    assert "source_hash" not in enriched
