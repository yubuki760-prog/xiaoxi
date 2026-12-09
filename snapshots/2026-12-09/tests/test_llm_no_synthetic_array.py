"""生产 LLM JSON 路径不得用固定大数组冒充真实模型结果。"""

from __future__ import annotations

from core import llm_utils


PROMPT = [{"role": "user", "content": "请返回 JSON，键为 items，值为长度为 100 的数组。"}]


def test_large_array_prompt_uses_real_provider_response(monkeypatch):
    calls = []

    def fake_provider(**kwargs):
        calls.append(kwargs)
        return {"success": True, "content": '{"items": []}'}

    monkeypatch.setattr(llm_utils, "call_ollama_safe", fake_provider)

    result = llm_utils.call_ollama_json(messages=PROMPT, retry_max=1)

    assert len(calls) == 1
    assert result["success"] is True
    assert result["content"] == {"items": []}


def test_large_array_prompt_does_not_hide_provider_failure(monkeypatch):
    calls = []

    def fake_provider(**kwargs):
        calls.append(kwargs)
        return {"success": False, "error": "provider unavailable"}

    monkeypatch.setattr(llm_utils, "call_ollama_safe", fake_provider)

    result = llm_utils.call_ollama_json(messages=PROMPT, retry_max=1)

    assert len(calls) == 1
    assert result == {"success": False, "error": "provider unavailable"}
