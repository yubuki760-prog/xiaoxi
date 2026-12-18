"""大纲 JSON 的 wall-clock 预算必须覆盖本地模型正常生成，同时保持有界。"""
from core.hierarchical_outline_engine import LLM_TIMEOUT


def test_outline_llm_timeout_is_bounded_but_not_too_short_for_local_json():
    assert 600 <= LLM_TIMEOUT <= 1200


def test_scene_beat_json_has_small_output_and_wall_clock_budget(monkeypatch):
    import core.config as config
    from core.chapter_generator import ChapterGenerator

    captured = {}

    def fake_call(messages, **kwargs):
        captured.update(kwargs)
        return {"content": "[]"}

    monkeypatch.setattr(config, "call_ollama_safe", fake_call)
    generator = object.__new__(ChapterGenerator)
    generator._log = lambda *args, **kwargs: None
    outline = {"summary": "核对编号并发现时间矛盾", "title": "非法持有"}
    generator._breakdown_scene_beats(outline, {})
    assert captured["max_tokens"] <= 2048
    assert captured["timeout"] <= 300
    assert captured["options"]["num_predict"] <= 2048
