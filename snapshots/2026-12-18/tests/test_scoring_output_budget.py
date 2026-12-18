"""主审必须保留全部维度，同时限制冗长评论与失控输出预算。"""
from __future__ import annotations

from core.quality_scoring_rules import BASE_DIMENSIONS, render_scoring_prompt


def test_scoring_prompt_requires_all_dimensions_and_compact_evidence(monkeypatch):
    import core.quality_scoring_rules as rules

    dimensions = [{**dim, "weight": dim["base_weight"]} for dim in BASE_DIMENSIONS]
    monkeypatch.setattr(rules, "_rsp_build_dynamic_profile", lambda *args: ({}, {}, args[3]))
    monkeypatch.setattr(rules, "_rsp_append_stage_baseline", lambda *args: None)
    monkeypatch.setattr(rules, "_rsp_append_worldview_baseline", lambda text, *args: text)
    monkeypatch.setattr(rules, "_rsp_append_aux_baselines", lambda text, *args: text)
    monkeypatch.setattr(rules, "_rsp_load_setting_ledger", lambda *args: {})
    monkeypatch.setattr(rules, "_rsp_append_ledger_baseline", lambda *args: None)
    prompt = render_scoring_prompt(
        "正文", 1, {"project_dir": "", "enable_external_fact_research": False},
        custom_rules=dimensions, chapter_info={"chapter_num": 1},
    )
    assert "所有维度都必须返回" in prompt
    assert "comment ≤60" in prompt
    assert "最多 3 条" in prompt
    for dim in BASE_DIMENSIONS:
        assert dim["name"] in prompt


def test_comprehensive_call_uses_bounded_output(monkeypatch):
    import core.config as config
    from core.quality_inspector import QualityInspector

    captured = {}

    def fake_call(messages, **kwargs):
        captured.update(kwargs)
        return {"success": False, "error": "stop-after-contract"}

    monkeypatch.setattr(config, "call_ollama_safe", fake_call)
    inspector = object.__new__(QualityInspector)
    inspector._log = lambda *args, **kwargs: None
    inspector._build_ai_quality_messages = lambda *args: []
    inspector._fallback_llm_chapter_check = lambda *args: {"score": None}
    inspector._ai_quality_check("正文", 1, {}, None, None, None, None)
    assert captured["max_tokens"] <= 4096
    assert captured["options"]["num_predict"] <= 4096
    assert captured["timeout"] == 900
