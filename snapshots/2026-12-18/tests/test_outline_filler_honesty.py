"""独立大纲填充器不得指定退役模型，也不得把占位概要称为完整成功。"""
from __future__ import annotations

from core.outline_detail_filler import OutlineDetailFiller


def test_secondary_path_uses_current_provider_not_gemma_alias():
    filler = object.__new__(OutlineDetailFiller)
    filler.__dict__.update({
        "_log": lambda *_args, **_kwargs: None,
        "_build_prompt": lambda _plan, _skeleton: "prompt",
    })
    calls = []

    def fake_call(_prompt, temperature, model_name=None):
        calls.append((temperature, model_name))
        return {"chapters": []}

    filler.__dict__["_call_ollama"] = fake_call

    result = filler._try_secondary_model({}, {})

    assert result["success"] is True
    assert calls == [(0.4, None)]


def test_rule_fallback_is_explicit_draft_not_completed_enrichment():
    filler = object.__new__(OutlineDetailFiller)
    filler.__dict__["_log"] = lambda *_args, **_kwargs: None
    skeleton = {"chapters": [{"title": "第一章"}]}

    result = filler._fallback_rule_based({"genre": "悬疑"}, skeleton)

    assert result["success"] is False
    assert result["degraded"] is True
    assert result["requires_llm_enrichment"] is True
    assert result["outline"]["chapters"][0]["summary"].startswith("第一章")
