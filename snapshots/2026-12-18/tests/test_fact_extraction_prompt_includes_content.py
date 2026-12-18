"""事实提取 prompt 必须包含本章正文；禁止无正文导致模型返回全空 schema。"""
from __future__ import annotations

from core.chapter_state_lifecycle_mixin import ChapterStateLifecycleMixin


class _Generator(ChapterStateLifecycleMixin):
    def _load_narrative_state_summary(self, _task_plan):
        return "暂无"

    def _robust_extract_json(self, raw):
        from core.llm_utils import extract_json_from_text

        return extract_json_from_text(raw) or {}


def test_extract_prompt_contains_full_chapter_content(monkeypatch):
    import core.llm_utils as llm_utils

    captured = {}

    def fake_llm_call(**kwargs):
        captured.update(kwargs)
        return {"success": True, "content": {"entities": []}}

    monkeypatch.setattr(llm_utils, "llm_call", fake_llm_call)
    content = "沈砚秋在灯下检查芯片，发现刻痕与旧案一致。" * 8
    _Generator()._extract_chapter_facts(content, {"chapter_num": 1})
    assert content in captured["user_prompt"]
    assert "【本章正文】" in captured["user_prompt"]


def test_string_response_is_parsed_without_losing_schema(monkeypatch):
    import core.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call", lambda **_kwargs: {
        "success": True, "content": '{"entities": [{"name": "沈砚秋"}]}',
    })
    result = _Generator()._extract_chapter_facts("正文" * 100, {"chapter_num": 1})
    assert result["entities"][0]["name"] == "沈砚秋"
