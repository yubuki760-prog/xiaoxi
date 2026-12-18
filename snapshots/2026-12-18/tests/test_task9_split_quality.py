"""Task 9 / AC-8：split 段间契约、缺口交付与全文质检窗口。"""
from __future__ import annotations

import inspect
import json

import pytest

from core.chapter_generator import ChapterGenerator
from core.quality_inspector import QualityInspector
from core.writing_context_contract import NormalizedWritingContext, normalize_feedback


def _generator() -> ChapterGenerator:
    gen = object.__new__(ChapterGenerator)
    gen.max_split_attempts = 1
    gen.min_split_word_count = 1
    gen.split_total_timeout = 600
    gen.enable_split = True
    gen.project_id = None
    gen.log_callback = lambda message, level="INFO": None
    gen.check_interruption = lambda: False
    return gen


def _inspector() -> QualityInspector:
    inspector = object.__new__(QualityInspector)
    inspector.quality_pass_threshold = 60
    inspector.professional_log_enabled = False
    inspector.internal_log_enabled = False
    inspector.project_id = None
    inspector.log_callback = lambda message: None
    return inspector


def _base_rules() -> dict:
    return {"word_count": {"min": 0, "max": 0}, "style_check": {"enabled": False}}


def _isolated_inspect(monkeypatch, inspector: QualityInspector) -> None:
    monkeypatch.setattr(inspector, "_inspection_header_context", lambda chapter, plan: (True, ""))
    monkeypatch.setattr(inspector, "_resolve_inspect_depth", lambda: 1)
    monkeypatch.setattr(inspector, "_build_ai_check_tasks", lambda *args, **kwargs: {})
    monkeypatch.setattr(inspector, "_run_ai_check_tasks", lambda tasks, rules: {})
    monkeypatch.setattr(inspector, "_merge_enhanced_dimensions", lambda *args: None)
    monkeypatch.setattr(inspector, "_score_and_analyze", lambda *args: None)
    monkeypatch.setattr(inspector, "_ai_comprehensive_analysis", lambda *args, **kwargs: {})
    monkeypatch.setattr(inspector, "_post_inspection_pipeline", lambda *args: None)
    monkeypatch.setattr(inspector, "_publish_inspection_side_effects", lambda *args: None)


def test_merge_cleans_four_part_directives_without_deleting_story() -> None:
    gen = _generator()
    parts = [
        "【注意】这是第一部分，后续还有内容...\n第一段正文开始。",
        "【注意】这是第二部分，请延续上文内容...\n第二段正文继续。",
        "【注意】这是第三部分，请继续生成...\n这是第三部分的线索，指向旧案。",
        "以下是第4/4部分：\n第四段收尾。第4部分的内容仍记录在档案里。",
    ]

    merged = gen._merge_split_contents(parts)

    for residue in ("【注意】", "第一部分", "第二部分", "第三部分，请", "以下是第4/4部分"):
        assert residue not in merged
    assert "第一段正文开始。" in merged
    assert "第二段正文继续。" in merged
    assert "这是第三部分的线索，指向旧案。" in merged
    assert "第4部分的内容仍记录在档案里。" in merged


def test_later_part_prompt_has_previous_tail_chapter_position_and_no_recopy() -> None:
    gen = _generator()
    prompts: list[str] = []
    first = "HEAD_MARKER_" + "甲" * 700 + "唯一尾句-灯灭。"

    def fake_model(prompt: str, options=None) -> str:
        prompts.append(prompt)
        return first if len(prompts) == 1 else "第二段正文。"

    gen._call_model_with_timeout = fake_model

    assert gen._generate_with_split("BASE_PROMPT", {}, 7) == first + "\n\n第二段正文。"
    assert len(prompts) == 2
    second = prompts[1]
    assert "唯一尾句-灯灭。" in second
    assert "HEAD_MARKER_" not in second
    assert "第7章" in second or "章节号：7" in second
    assert "2/2" in second and "第2段" in second or "第 2/2 部分" in second
    assert "禁止复述" in second or "不得复述" in second
    assert "编辑" in second and "提示" in second


@pytest.mark.parametrize("failure_mode", ["empty", "exception"])
def test_missing_or_failed_part_falls_back_and_reports_gap(monkeypatch, failure_mode: str) -> None:
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    gen = _generator()
    logs: list[str] = []
    gen.log_callback = lambda message, level="INFO": logs.append(str(message))
    calls = 0

    def fake_model(prompt: str, options=None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "第一段完整正文。"
        if calls == 2:
            if failure_mode == "exception":
                raise RuntimeError("part failed")
            return ""
        return "完整整章回退稿。"

    gen._call_model_with_timeout = fake_model

    result = gen._generate_with_split("BASE_PROMPT", {}, 3)

    assert result == "完整整章回退稿。"
    assert "第一段完整正文。" not in result
    report = gen.last_split_report
    assert report["complete"] is False
    assert report["missing_parts"] == [2]
    expected_key = "failed_parts" if failure_mode == "exception" else "empty_parts"
    assert report[expected_key] == [2]
    assert any("缺段" in message or "不完整" in message for message in logs)


def test_merge_single_short_part_keeps_normal_text() -> None:
    gen = _generator()
    short = "这是一个完整的短章，只有一段，不应被改写或扩写。"
    assert gen._merge_split_contents([short]) == short


def _late_cliche_case() -> tuple[QualityInspector, str, int, str, dict]:
    inspector = _inspector()
    phrase = "后半常用表达"
    start = 4005
    content = "甲" * start + phrase * 8 + "\n结尾收束。"
    rules = {
        "word_count": {"min": 0, "max": 0},
        "style_check": {"enabled": True, "ai_cliche_words": [phrase], "max_cliche_count": 0},
    }
    return inspector, phrase, start, content, rules


def test_late_cliche_is_advisory_without_feedback_by_default() -> None:
    inspector, phrase, start, content, rules = _late_cliche_case()
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}

    inspector._run_basic_sync_checks(content, rules, result)

    style = result["checks"]["style"]
    assert style["mode"] == "advisory"
    assert style["advisory"] is True
    assert style["findings"]
    assert result["passed"] is True
    assert result["issues"] == []
    assert result["suggestions"] == []
    style_feedback = [
        item for item in result.get("revision_suggestions", [])
        if item.get("source") == "ai_cliche"
    ]
    assert style_feedback == [], "词频信号不得进入重写反馈；其他独立扫描器结果不受影响"
    assert result.get("advisory_findings"), "词频信号必须保留为独立 advisory"
    assert result["scores"]["style"] == 100


def test_late_cliche_enforce_keeps_position_window_and_structured_feedback() -> None:
    inspector, phrase, start, content, rules = _late_cliche_case()
    rules["style_check"]["mode"] = "enforce"
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}

    inspector._run_basic_sync_checks(content, rules, result)

    hints = result.get("revision_suggestions") or []
    assert hints, "显式 enforce 时，4000 字后的问题必须形成定向修订建议"
    hint = hints[0]
    assert hint["position"] == start
    assert hint["char_start"] == start
    assert hint["window"]["start"] <= start < hint["window"]["end"]
    assert phrase in hint["snippet"]
    issue_text = json.dumps(result["issues"], ensure_ascii=False)
    assert f"position={start}" in issue_text
    assert "window=" in issue_text
    normalized = normalize_feedback(result)
    prompt = NormalizedWritingContext(feedback=normalized).render_feedback()
    assert str(start) in prompt and phrase in prompt
    from core.chapter_quality_gateway import build_targeted_feedback

    gateway_feedback = build_targeted_feedback(result, 40)
    assert str(start) in gateway_feedback and phrase in gateway_feedback


def test_genre_forbidden_word_remains_l1_feedback_not_new_veto() -> None:
    inspector = _inspector()
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}

    inspector._run_basic_sync_checks(
        "他看见量子与剑光。", _base_rules(), result,
        {"forbidden_words": ["量子"]},
    )

    assert result["passed"] is True
    assert any(item.get("term") == "量子" for item in result["revision_suggestions"])


def test_timeout_gap_report_keeps_completed_part_out_of_missing(monkeypatch) -> None:
    gen = _generator()
    clock = iter([0.0, 0.0, 0.0, 1000.0])
    monkeypatch.setattr("time.time", lambda: next(clock, 1000.0))

    def fake_model(prompt: str, options=None) -> str:
        if "拆分续写位置" in prompt or "拆分生成位置" in prompt:
            return "第一段已完成。"
        return "整章回退稿。"

    gen._call_model_with_timeout = fake_model
    assert gen._generate_with_split("BASE", {}, 5) == "整章回退稿。"
    assert gen.last_split_report["ok"] == 1
    assert gen.last_split_report["missing_parts"] == [2]
    assert gen.last_split_report["complete"] is False


def test_short_chapter_minor_cliche_keeps_existing_no_issue_behavior() -> None:
    inspector = _inspector()
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}
    rules = {
        "word_count": {"min": 0, "max": 0},
        "style_check": {"enabled": True, "ai_cliche_words": ["仿佛"], "max_cliche_count": 5},
    }

    inspector._run_basic_sync_checks("他仿佛看见山门。", rules, result, {})

    assert result["passed"] is True
    assert result["issues"] == []


def test_early_repetition_does_not_starve_late_distinct_term_scan() -> None:
    inspector = _inspector()
    content = "早词" * 40 + "戊" * 4000 + "后段禁词"
    findings = inspector._locate_terms(content, ["早词", "后段禁词"], "test")
    assert any(item["term"] == "后段禁词" and item["char_start"] >= 4000 for item in findings)


def test_existing_granular_scanner_late_position_enters_feedback() -> None:
    inspector = _inspector()
    start = 4005
    content = "甲" * start + "这里的的错误需要修改。" + "庚" * 200
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}

    inspector._run_basic_sync_checks(content, _base_rules(), result, {})

    hints = result.get("revision_suggestions") or []
    assert any(
        item.get("source") == "granular_revision" and item.get("char_start") == start + 2
        for item in hints
    )
    assert result["passed"] is True, "L1 修订提示不得单独否决章节"


def test_same_term_last_hit_after_4000_survives_sampling_cap() -> None:
    inspector = _inspector()
    term = "重复禁词"
    content = term * 20 + "辛" * 4000 + term

    findings = inspector._locate_terms(content, [term], "test")

    assert any(item["char_start"] >= 4000 for item in findings)


def test_late_issue_survives_feedback_cap() -> None:
    inspector = _inspector()
    early_terms = [f"早禁词{i}" for i in range(12)]
    late_term = "末尾禁词"
    content = "".join(early_terms) + "己" * 4000 + late_term
    result = {"checks": {}, "scores": {}, "issues": [], "suggestions": [], "passed": True}

    inspector._run_basic_sync_checks(
        content, _base_rules(), result,
        {"user_rejections": [*early_terms, late_term]},
    )

    hints = result["revision_suggestions"]
    assert any(item["term"] == late_term and item["char_start"] >= 4000 for item in hints)


def test_explicit_rejection_after_4000_fails_full_inspection(monkeypatch) -> None:
    inspector = _inspector()
    _isolated_inspect(monkeypatch, inspector)
    phrase = "后半禁术"
    start = 4010
    content = "乙" * start + phrase + "。后文继续。"

    result = inspector.inspect_chapter(
        content=content,
        chapter_num=9,
        quality_rules=_base_rules(),
        task_plan={"user_rejections": [phrase]},
        outline_data=None,
    )

    assert result["passed"] is False
    hints = result.get("revision_suggestions") or []
    assert any(item.get("char_start") == start for item in hints)
    assert any(f"position={start}" in str(issue) for issue in result["issues"])


def test_llm_scoring_covers_head_tail_and_caps_risk_windows(monkeypatch) -> None:
    inspector = _inspector()
    calls: list[dict] = []

    def fake_render(content, chapter_num, task_plan, **kwargs):
        return "HEAD_MARKER\n" + content[:3000]

    def fake_call(messages, options=None, **_kwargs):
        calls.append({"messages": messages, "options": options})
        return {"success": True, "content": "{}"}

    monkeypatch.setattr("core.quality_scoring_rules.render_scoring_prompt", fake_render)
    monkeypatch.setattr(
        "core.quality_scoring_rules.parse_scoring_result",
        lambda raw, **_kwargs: {"overall_score": 80, "passed": True, "issues": [], "suggestions": []},
    )
    monkeypatch.setattr("core.config.call_ollama_safe", fake_call)

    prompt_lengths = []
    for length in (6000, 12000, 24000):
        risk_start = 4005
        content = (
            "HEAD_BODY"
            + "丙" * risk_start
            + "RISK_MARKER_4005"
            + "丁" * (length - risk_start - 40)
            + f"TAIL_MARKER_{length}"
        )
        findings = [
            {"position": position, "window": {"start": max(0, position - 100), "end": position + 100}}
            for position in range(4000, length - 500, 500)
        ]
        result = inspector._ai_quality_check(
            content, 1, {}, deterministic_findings=findings
        )
        assert result["overall_score"] == 80
        prompt = calls[-1]["messages"][1]["content"]
        assert "HEAD_MARKER" in prompt
        assert f"TAIL_MARKER_{length}" in prompt
        assert "RISK_MARKER_4005" in prompt
        assert prompt.count("【高风险窗口") <= 2
        prompt_lengths.append(len(prompt))

    assert len(calls) == 3, "章节变长不得逐窗口增加 LLM 调用"
    assert max(prompt_lengths) < 16000, "送审证据必须有界"


def test_chunked_engine_has_explicit_non_main_chain_contract() -> None:
    module_doc = inspect.getdoc(__import__("core.chunked_generation_engine", fromlist=["*"])) or ""
    assert "非主链" in module_doc
    assert "不接入" in module_doc and "第三套" in module_doc
    cg_source = inspect.getsource(ChapterGenerator)
    assert "chunked_generation_engine" not in cg_source


def test_chunked_plan_and_completeness_contract() -> None:
    from core.chunked_generation_engine import ChunkedGenerationEngine

    engine = ChunkedGenerationEngine(log_callback=lambda *args: None)
    chunks = engine.plan_chunks(4000)
    assert len(chunks) == 3
    assert sum(item["target_words"] for item in chunks) == 4000
    sizes = [item["target_words"] for item in chunks]
    assert max(sizes) - min(sizes) <= 1
    assert not hasattr(__import__("core.chunked_generation_engine", fromlist=["*"]),
                       "get_chunked_generation_engine")

    def gen(index, words, context):
        assert context or index == 1
        return "" if index == 2 else "完整段"

    output = engine.generate_long_text(3000, gen)
    assert output == "完整段"
    assert engine.last_report["complete"] is False
    assert engine.last_report["empty_chunks"] == [2]
