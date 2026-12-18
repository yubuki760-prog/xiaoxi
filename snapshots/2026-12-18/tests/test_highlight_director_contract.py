"""高光导演的输入容错与空模型输出不得污染章节 Prompt。"""
from __future__ import annotations

from core.highlight_director import HighlightDirector


def _director(monkeypatch, response):
    director = HighlightDirector(log_callback=lambda *_a, **_k: None)
    monkeypatch.setattr("core.highlight_director.call_ollama_safe", lambda *a, **k: response)
    monkeypatch.setattr(director, "_robust_extract_json", lambda raw: response.get("data"))
    return director


def test_non_dict_beats_are_skipped_without_crashing(monkeypatch):
    director = HighlightDirector(log_callback=lambda *_a, **_k: None)

    result = director.analyze_and_direct(
        1, [None, "bad", {"depth_requirement": "low"}], "", None
    )

    assert result == ""


def test_valid_directive_contains_only_non_empty_fields(monkeypatch):
    data = {
        "tension_arc": "压抑到爆发",
        "subtext_and_pacing": "表面顺从，实际试探",
        "micro_expressions": "指尖收紧",
    }
    director = _director(monkeypatch, {"content": "{}", "data": data})
    beats = [{"beat_id": "b1", "depth_requirement": "high", "action": "谈判"}]

    result = director.analyze_and_direct(2, beats, "前情", {})

    assert "压抑到爆发" in result
    assert "表面顺从" in result
    assert "指尖收紧" in result


def test_empty_model_payload_returns_empty_without_success_log(monkeypatch):
    logs: list[str] = []
    director = HighlightDirector(log_callback=lambda msg, **kw: logs.append(str(msg)))
    monkeypatch.setattr("core.highlight_director.call_ollama_safe", lambda *a, **k: {"content": "{}"})
    monkeypatch.setattr(director, "_robust_extract_json", lambda raw: {})

    result = director.analyze_and_direct(
        2, [{"beat_id": "b1", "depth_requirement": "高"}], "", None
    )

    assert result == ""
    assert not any("推演完成" in message for message in logs)


def test_empty_or_non_string_directive_fields_do_not_pollute_prompt(monkeypatch):
    data = {
        "tension_arc": "   ",
        "subtext_and_pacing": {"unexpected": "object"},
        "micro_expressions": ["指尖收紧"],
    }
    director = _director(monkeypatch, {"content": "{}", "data": data})
    beats = [{"beat_id": "b1", "depth_requirement": "high"}]

    result = director.analyze_and_direct(2, beats, "", None)

    assert result == ""


def test_partial_string_fields_render_only_non_empty_lines(monkeypatch):
    data = {"tension_arc": "压抑到爆发", "subtext_and_pacing": None}
    director = _director(monkeypatch, {"content": "{}", "data": data})
    beats = [{"beat_id": "b1", "depth_requirement": "high"}]

    result = director.analyze_and_direct(2, beats, "", None)

    assert "压抑到爆发" in result
    assert "潜台词与爽点节奏" not in result
    assert "微表情与环境烘托" not in result


def test_none_previous_context_and_bad_beat_values_do_not_crash(monkeypatch):
    data = {"tension_arc": "压抑到爆发"}
    director = _director(monkeypatch, {"content": "{}", "data": data})
    beats = [{
        "beat_id": None,
        "depth_requirement": " high ",
        "action": {"unexpected": "object"},
        "focus_type": None,
    }]

    result = director.analyze_and_direct(2, beats, None, None)

    assert "压抑到爆发" in result
