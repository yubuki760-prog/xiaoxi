"""最终 prompt 的关键事实/伏笔证据核验：只诊断，不保存正文。"""

from core.chapter_generator import ChapterGenerator
from core.prose_prompt_audit import audit_prompt_blocks


def test_required_fact_evidence_checks_final_prompt_without_storing_text():
    report = audit_prompt_blocks(
        ["【本章事实与因果边界】\n主角仍持有旧工牌；门卫在夜间值守"],
        required_evidence=[
            {"id": "fact-1", "text": "主角仍持有旧工牌", "kind": "fact"},
            {"id": "seed-1", "text": "旧工牌来源未解释", "kind": "foreshadow"},
            {"text": "  ", "kind": "fact"},
        ],
    )
    assert report["required_evidence_total"] == 2
    assert report["required_evidence_missing"] == [
        {"id": "seed-1", "kind": "foreshadow",
         "text_sha256": report["required_evidence"][1]["text_sha256"]}
    ]
    assert report["required_evidence_complete"] is False
    assert all("text" not in item for item in report["required_evidence"])
    assert report["required_evidence"][0]["present"] is True


def _prompt_generator():
    generator = ChapterGenerator()
    generator._bcp_opening_iron_rules = lambda *args: None
    generator._bcp_opening_guidance = lambda *args: None
    generator._bcp_writing_context_contract = lambda *args: None
    generator._bcp_character_state = lambda *args: None
    generator._bcp_project_guidance = lambda *args: None
    generator._bcp_narrative_contract = lambda *args: None
    generator._verify_author_directive_prompt = lambda *args: None
    generator._format_context_summary = lambda *args, **kwargs: "上一章事实"
    return generator


def test_prompt_shadow_receives_memory_facts_and_open_foreshadow_evidence(monkeypatch):
    generator = _prompt_generator()
    monkeypatch.setattr(generator, "_collect_memory_state", lambda context, chapter: {
        "facts": ["主角仍持有旧工牌"]
    }, raising=False)
    task_plan = {"genre": "都市", "project_dir": "", "prompt_shadow_audit": True}
    context = {"foreshadowing_seeds": [
        {"id": "fs-1", "description": "旧工牌来源未解释", "status": "open"}
    ]}
    warnings = []
    generator._log = lambda msg, level="INFO": warnings.append((msg, level))
    generator._build_chapter_prompt(2, task_plan, context, None, {"summary": "核查记录"})
    report = generator._last_prompt_block_audit
    assert warnings and warnings[0][1] == "WARN"
    assert "2 项" in warnings[0][0]
    assert report["required_evidence_total"] == 2
    assert [item["id"] for item in report["required_evidence"]] == ["fact-0", "fs-1"]
    # 桩禁用了叙事契约块；这里只验证证据收集与接线，不声称它们已注入。
    assert len(report["required_evidence_missing"]) == 2
