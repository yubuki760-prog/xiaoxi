"""N4 未评估状态与冷读器契约：失败可见、span 可核、限调用且不阻断。"""

import pytest

from core.chapter_generator import ChapterGenerator
from core.prose_cold_reader import ColdReadBudget, ColdReadRequest, read_prose_cold


def _result(parsed, quality_rules=None):
    generator = ChapterGenerator()
    return generator._normalize_quality_result(parsed, quality_rules)


def test_missing_ai_trace_is_not_evaluated_even_though_legacy_score_zero():
    result = _result({"score": 80, "issues": [], "suggestions": []})
    assert result["ai_cliche_score"] == 0  # 不改既有总分规则
    assert result["ai_trace_evaluated"] is False
    assert result["ai_trace_status"] == "not_evaluated"


def test_explicit_ai_trace_score_is_evaluated_but_not_deducted_by_default():
    result = _result({"score": 80, "ai_cliche_score": 35, "issues": [], "suggestions": []})
    assert result["ai_cliche_score"] == 35
    assert result["ai_trace_evaluated"] is True
    assert result["ai_trace_status"] == "evaluated"
    assert result["score"] == 80
    assert result.get("ai_cliche_flagged") is not True
    assert result["ai_trace_advisory"] is True


def test_explicit_enforce_restores_ai_trace_deduction():
    result = _result({
        "score": 80, "ai_cliche_score": 35, "issues": [], "suggestions": [],
    }, {"style_check": {"mode": "enforce"}})
    assert result["score"] == 70
    assert result.get("ai_cliche_flagged") is True


def test_fallback_does_not_score_or_deduct_cliches():
    generator = ChapterGenerator.__new__(ChapterGenerator)
    generator._log = lambda *args, **kwargs: None
    content = "他缓缓开口，嘴角勾起，眼中闪过一丝复杂。" * 3
    result = generator._fallback_quality_check(content, 1, {"words_per_chapter": 1000})
    assert result["ai_trace_status"] == "not_evaluated"
    assert "ai_cliche_score" not in result or result["ai_cliche_score"] is None
    assert not any("AI写作痕迹偏重" in issue for issue in result["issues"])
    assert result["score"] == 80


def _request(text="他推开门。她坐在窗边。", **kwargs):
    return ColdReadRequest(text=text, chapter=3, genre="都市", **kwargs)


def test_empty_context_is_not_evaluated_and_makes_no_model_call():
    calls = []
    result = read_prose_cold(_request("  \n"), model_call=lambda *a, **k: calls.append(1))
    assert result["status"] == "insufficient_context"
    assert result["findings"] == []
    assert result["evaluated"] is False
    assert calls == []


def test_timeout_and_exception_are_explicit_not_blocking():
    def timeout_call(*args, **kwargs):
        raise TimeoutError("late response")

    timeout = read_prose_cold(_request(), model_call=timeout_call)
    assert timeout["status"] == "timeout"
    assert timeout["evaluated"] is False
    assert timeout["blocking"] is False

    def broken_call(*args, **kwargs):
        raise RuntimeError("provider down")

    broken = read_prose_cold(_request(), model_call=broken_call)
    assert broken["status"] == "not_evaluated"
    assert broken["error_type"] == "RuntimeError"


@pytest.mark.parametrize("raw", ["not json", "<<<>>>"])
def test_unrecoverable_json_is_parse_failed(raw):
    result = read_prose_cold(_request(), model_call=lambda *a, **k: raw)
    assert result["status"] == "parse_failed"
    assert result["evaluated"] is False
    assert result["findings"] == []


def test_repaired_truncated_json_is_marked_not_direct():
    result = read_prose_cold(_request(), model_call=lambda *a, **k: '{"findings": [')
    assert result["status"] == "no_findings"
    assert result["parse_status"] == "repaired_or_extracted"
    assert result["warnings"] == ["json_repaired_or_extracted"]


def test_valid_findings_require_exact_source_span_and_allow_keep():
    text = "他猛地抬头。他突然转身。"
    raw = {
        "findings": [
            {"start": 0, "end": 5, "category": "rhythm", "observation": "连续动作开头", "suggestion": "可保留", "decision": "keep", "confidence": "low"},
            {"start": 0, "end": 999, "category": "fact", "observation": "越界", "suggestion": "拒绝", "decision": "revise"},
        ]
    }
    result = read_prose_cold(_request(text), model_call=lambda *a, **k: raw)
    assert result["status"] == "ok"
    assert len(result["findings"]) == 1
    finding = result["findings"][0]
    assert finding["evidence"] == text[0:5]
    assert finding["decision"] == "keep"
    assert finding["blocking"] is False
    assert result["warnings"] == ["dropped_invalid_span"]


def test_empty_findings_are_no_findings_not_forced_advice():
    result = read_prose_cold(_request(), model_call=lambda *a, **k: {"findings": []})
    assert result["status"] == "no_findings"
    assert result["findings"] == []
    assert result["evaluated"] is True


def test_budget_limits_characters_spans_and_one_call():
    calls = []
    budget = ColdReadBudget(max_input_chars=8, max_context_chars=0, max_spans=2, max_calls=1, timeout_seconds=3)
    request = _request("一二三四五六七八九十", contexts=["秘密上下文"])

    def model_call(messages, **kwargs):
        calls.append((messages, kwargs))
        return {"findings": []}

    read_prose_cold(request, model_call=model_call, budget=budget)
    assert len(calls) == 1
    prompt = calls[0][0][-1]["content"]
    assert "秘密上下文" not in prompt  # 超预算上下文不发送
    assert "一二三四五六七八" in prompt
    assert calls[0][1]["timeout"] == 3
    second = read_prose_cold(request, model_call=model_call, budget=budget, call_count=1)
    assert second["status"] == "not_evaluated"
    assert second["reason"] == "call_budget_exhausted"
    assert len(calls) == 1


def test_provider_refusal_and_empty_content_are_not_evaluated_or_parse_failed():
    refusal = read_prose_cold(_request(), model_call=lambda *a, **k: {"success": False, "error": "content_filter"})
    assert refusal["status"] == "not_evaluated"
    assert refusal["reason"] == "provider_unsuccessful"
    empty = read_prose_cold(_request(), model_call=lambda *a, **k: {"content": ""})
    assert empty["status"] == "parse_failed"
    assert empty["evaluated"] is False


def test_finding_count_and_span_chars_are_limited():
    text = "他抬头。他转身。"
    raw = {"findings": [
        {"start": 0, "end": 3, "observation": "一"},
        {"start": 4, "end": 7, "observation": "二"},
        {"start": 0, "end": 8, "observation": "过大"},
    ]}
    result = read_prose_cold(_request(text), model_call=lambda *a, **k: raw, budget=ColdReadBudget(max_spans=1, max_span_chars=3))
    assert len(result["findings"]) == 1
    assert "finding_limit_reached" in result["warnings"]


def test_usage_is_reported_but_failure_to_record_does_not_change_read():
    raw = {"findings": [], "usage": {"prompt_eval_count": 100, "eval_count": 20}}
    result = read_prose_cold(_request(), model_call=lambda *a, **k: raw, usage_recorder=lambda usage: (_ for _ in ()).throw(RuntimeError("db locked")))
    assert result["status"] == "no_findings"
    assert result["usage"] == {"prompt_eval_count": 100, "eval_count": 20}
    assert result["usage_status"] == "report_only_recorder_failed"


def test_author_context_gets_priority_before_body_when_input_budget_small():
    seen = []
    budget = ColdReadBudget(max_input_chars=40, max_context_chars=30)
    request = _request("正文" * 40, author_directives="作者明确要求：保留这句自然幽默", scene="沉重场景不得强行玩梗")
    read_prose_cold(request, model_call=lambda messages, **k: seen.append(messages) or {"findings": []}, budget=budget)
    prompt = seen[0][-1]["content"]
    assert "作者明确要求" in prompt
    assert "沉重场景" in prompt
    assert len(request.text) > 40


def _captured_prompt(project_dir="", settings=None, **kwargs):
    seen = []
    request = _request(project_dir=project_dir, **kwargs)
    result = read_prose_cold(
        request,
        model_call=lambda messages, **k: seen.append(messages[-1]["content"]) or {"findings": []},
        settings=settings,
    )
    assert result["status"] == "no_findings"
    return seen[0]


def test_strong_absurd_review_is_opt_in_and_covers_five_questions():
    from core.prose_preference_policy import ProseSettings

    default_prompt = _captured_prompt(settings=ProseSettings(comedy_archetype="natural"))
    assert "强者抽象剧情专项" not in default_prompt

    # read_prose_cold 的 settings 注入不经过项目文件，直接验证同一显式设置的渲染。
    seen = []
    read_prose_cold(
        _request(),
        model_call=lambda messages, **k: seen.append(messages[-1]["content"]) or {"findings": []},
        settings=ProseSettings(comedy_archetype="strong_absurd"),
    )
    prompt = seen[0]
    assert "强者抽象剧情专项" in prompt
    for term in ("目标", "逻辑", "实力", "世界反应", "推进"):
        assert term in prompt
    for term in ("无动机发癫", "为梗降智", "临时战力", "后果消失", "重复膜拜"):
        assert term in prompt
    assert "blocking" not in prompt.split("只输出一个 JSON 对象")[0]


def test_strong_absurd_project_setting_reaches_cold_read_without_touching_policy_file(tmp_path):
    from core.prose_preference_policy import save_project_overrides

    save_project_overrides(tmp_path, {"comedy_archetype": "strong_absurd"})
    prompt = _captured_prompt(project_dir=str(tmp_path))
    assert "强者抽象剧情专项" in prompt


def test_deterministic_signals_are_low_priority_hints_without_creating_findings():
    text = "他不是害怕，而是愤怒；不是退缩，而是向前。\n" * 3
    seen = []
    result = read_prose_cold(
        _request(text),
        model_call=lambda messages, **kwargs: seen.append(messages[-1]["content"]) or {"findings": []},
    )

    assert result["status"] == "no_findings"
    assert result["findings"] == []
    assert result["signal_hints"]["status"] == "ok"
    assert result["signal_hints"]["rule_version"] == "n0-signals/1.1"
    assert result["signal_hints"]["active_count"] > 0
    assert result["signal_hints"]["scope_chars"] == result["input_chars"]
    prompt = seen[0]
    assert "确定性文本线索（低优先级，不是问题结论）" in prompt
    assert "contrast_cluster" in prompt
    assert "必须由你结合上下文核实" in prompt


def test_signal_analysis_failure_does_not_block_cold_read(monkeypatch):
    from core import prose_cold_reader

    def broken(*args, **kwargs):
        raise RuntimeError("signal crash")

    monkeypatch.setattr(prose_cold_reader, "analyze_text", broken)
    result = read_prose_cold(_request(), model_call=lambda *a, **k: {"findings": []})
    assert result["status"] == "no_findings"
    assert result["signal_hints"]["status"] == "unavailable"
    assert result["signal_hints"]["error_type"] == "RuntimeError"


def test_prompt_contains_no_ai_probability_or_automatic_rewrite_instruction():
    seen = []
    read_prose_cold(_request(), model_call=lambda messages, **k: seen.append(messages) or {"findings": []})
    prompt = seen[0][-1]["content"]
    assert "AI 概率" not in prompt
    assert "直接改写" not in prompt
    assert "不得为了显示审查价值而删除自然幽默" in prompt
    assert "author_explicit" in prompt

