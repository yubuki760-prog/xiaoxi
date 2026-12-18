"""P376: 创意设定生成对坏输入、坏LLM载荷与重复卡片安全。"""
from __future__ import annotations

from typing import Any

from core.creative_adaptive_engine import CreativeAdaptiveEngine, CreativeDirection


def _engine() -> CreativeAdaptiveEngine:
    return CreativeAdaptiveEngine(log_callback=lambda msg, level="INFO": None)


def _direction() -> CreativeDirection:
    return CreativeDirection(
        direction_id="d", direction_name="方向", genre_tags=["通用"],
        core_hook="钩子", world_rules=["规则"], character_hints=["人物"],
        conflict_types=["冲突"],
    )


def test_genre_seed_and_direction_accept_bad_inputs() -> None:
    engine = _engine()
    assert engine.infer_genres(None) == ("通用", ["通用"])
    assert engine.generate_seed(None) >= 0
    direction = engine.pick_creative_direction(None, seed="bad")
    assert direction.direction_id
    assert engine.pick_creative_direction(["科幻", None], seed=3).direction_id


def test_parse_batch_cards_filters_bad_rows_and_deduplicates_batch() -> None:
    engine = _engine()
    existing = [{"name": "已有"}]
    parsed = [
        None, "bad", {}, {"name": "空摘要", "summary": ""},
        {"name": "已有", "summary": "重复"},
        {"name": "新卡", "summary": "具体设定", "traits": None},
        {"name": "新卡", "summary": "同批重复"},
    ]
    cards = engine._ca_parse_batch_cards(parsed, existing)
    assert [card["name"] for card in cards] == ["新卡"]
    assert cards[0]["traits"] == []
    assert engine._ca_parse_batch_cards(None, existing) == []
    assert engine._ca_parse_batch_cards([{"name": "x", "summary": "y"}], None) != []


def test_run_batch_handles_non_mapping_result_and_bad_json() -> None:
    engine = _engine()

    def broken(**kwargs: Any) -> Any:
        return None

    assert engine._ca_run_batch(broken, "s", "u", 1, [], attempt_count=1) == []

    def bad_json(**kwargs: Any) -> Any:
        return {"content": "not-json"}

    assert engine._ca_run_batch(bad_json, "s", "u", 1, [], attempt_count=1) == []


def test_missing_card_types_normalize_bad_sets_and_genres() -> None:
    engine = _engine()
    assert engine._get_missing_card_types(None, None)
    missing = engine._get_missing_card_types({"character"}, ["修仙", None])
    assert "character" not in missing
    assert "item" in missing


def test_adaptive_generation_bad_existing_cards_and_target(monkeypatch: Any) -> None:
    engine = _engine()
    monkeypatch.setattr(engine, "generate_creative_settings", lambda **kwargs: [])
    assert engine.adaptive_generate_cards(None, None, None) == []
    assert engine.adaptive_generate_cards("需求", [None, "bad"], "bad") == []

    existing = [{"name": f"卡{i}", "tags": None} for i in range(5)]
    monkeypatch.setattr(
        "core.config.call_ollama_safe",
        lambda **kwargs: {"content": "[]"},
    )
    assert engine.adaptive_generate_cards("都市", existing, 8) == []


def test_prompt_builders_accept_bad_optional_fields() -> None:
    engine = _engine()
    prompt = engine._ca_build_user_message(None, None, None, None, None)
    assert "请创造" in prompt
    assert "A" in engine._ca_build_batch_prompt("base", 1, 2, [None, {"name": "A"}, "bad"])
    assert "无" in engine._ca_build_batch_prompt("base", 1, 2, [None, "bad"])


def test_adaptive_real_return_paths_filter_bad_and_duplicate_cards(monkeypatch: Any) -> None:
    engine = _engine()
    monkeypatch.setattr(
        engine,
        "generate_creative_settings",
        lambda **kwargs: [None, "bad", {"name": "已有", "summary": "重复"}, {"name": "完整", "summary": "有效"}],
    )
    full = engine.adaptive_generate_cards("修仙", [{"name": "已有"}], 2)
    assert [card["name"] for card in full] == ["完整"]

    existing = [{"name": f"旧{i}", "tags": ["都市"]} for i in range(5)]
    monkeypatch.setattr(
        "core.config.call_ollama_safe",
        lambda **kwargs: {"content": '[{"name":"补充","summary":"具体"},{"name":"补充","summary":"重复"}]'},
    )
    light = engine.adaptive_generate_cards("都市", existing, 8)
    assert [card["name"] for card in light] == ["补充"]


def test_generate_creative_settings_caps_to_requested_target(monkeypatch: Any) -> None:
    engine = _engine()
    monkeypatch.setattr(
        "core.config.call_ollama_safe",
        lambda **kwargs: {"content": '[{"name":"A","summary":"甲"},{"name":"B","summary":"乙"}]'},
    )
    cards = engine.generate_creative_settings("需求", ["通用"], _direction(), target_cards=1)
    assert [card["name"] for card in cards] == ["A"]
