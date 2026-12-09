"""冷读信号线索：豁免、限量、非结论语义。"""

from core.prose_cold_reader import ColdReadBudget, ColdReadRequest, read_prose_cold
from core.prose_signal_hints import cold_read_hints, render_cold_read_hints
from core.prose_text_signals import RULE_VERSION


def test_cold_read_hints_cap_items_and_render_as_unverified_clues():
    analysis = {
        "status": "ok", "schema_version": RULE_VERSION,
        "signals": [
            {"signal_type": "contrast_cluster", "start": 0, "end": 4, "evidence": "不是A而是B", "exempted": False},
            {"signal_type": "system_panel", "exempted": True},
        ] + [
            {"signal_type": f"extra_{i}", "start": i, "end": i + 1, "evidence": "句", "exempted": False}
            for i in range(8)
        ],
    }
    hints = cold_read_hints(analysis, limit=1)
    assert hints["active_count"] == 9
    assert hints["coordinate_basis"] == "normalized_lf_text"
    assert len(hints["items"]) == 1
    assert hints["items"][0]["signal_type"] == "contrast_cluster"
    prompt_block = render_cold_read_hints(hints)
    assert "低优先级，不是问题结论" in prompt_block
    assert "必须由你结合上下文核实" in prompt_block
    assert "system_panel" not in prompt_block
    assert "start=" not in prompt_block  # 归一化坐标不直接充当原始正文 span
    assert render_cold_read_hints(cold_read_hints({"status": "unavailable", "signals": []})) == ""


def test_hints_are_omitted_before_author_context_when_budget_is_tight(monkeypatch):
    from core import prose_cold_reader

    analysis = {
        "status": "ok", "schema_version": RULE_VERSION,
        "signals": [{"signal_type": "contrast_cluster", "start": 0, "end": 4,
                     "evidence": "不是A而是B", "exempted": False}],
    }
    monkeypatch.setattr(prose_cold_reader, "analyze_text", lambda *a, **k: analysis)
    seen = []
    request = ColdReadRequest(text="正文" * 30, author_directives="作者要求保留自然幽默")
    budget = ColdReadBudget(max_input_chars=60, max_context_chars=45)
    result = read_prose_cold(
        request, budget=budget,
        model_call=lambda messages, **k: seen.append(messages[-1]["content"]) or {"findings": []},
    )
    prompt = seen[0]
    assert "作者要求保留自然幽默" in prompt
    assert "确定性文本线索" not in prompt
    assert result["signal_hints"]["included_in_prompt"] is False
