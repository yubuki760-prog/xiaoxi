"""项目创建卡片保底必须保留用户原始需求与题材。"""
from __future__ import annotations

from types import SimpleNamespace

from tests.test_project_creation_service import _service


def test_generate_project_plan_restores_original_prompt_for_card_floor(monkeypatch):
    """merged_spec 白名单投影不能让卡片创作丢失用户钦定题材与需求。"""
    service, owner = _service()
    prompt = "书名：雨夜修件人；题材：近未来都市悬疑；旧物修复师发现案件线索"
    captured = {}

    monkeypatch.setattr(service, "_generate_setting_cards", lambda *_args: None)

    class _CapturingCardManager:
        def __init__(self, log_callback=None):
            del log_callback

        def ensure_cards(self, _project_dir, spec):
            captured.update(spec)
            return {"success": False}

    monkeypatch.setattr(
        "core.setting_card_manager.SettingCardManager", _CapturingCardManager,
    )
    monkeypatch.setattr(service, "_create_setting_catalog", lambda *_args: None)
    monkeypatch.setattr(service, "_apply_outline_mode", lambda *_args: None)
    monkeypatch.setattr(service, "generate_initial_states", lambda *_args: None)
    owner.project_plan_builder = SimpleNamespace(
        elaborate_plan=lambda spec: spec,
        save_plan=lambda plan, project_dir: None,
    )

    service.generate_project_plan(
        {"title": "雨夜修件人", "genre": "近未来都市悬疑", "user_prompt": "确认创建"},
        {"original_prompt": prompt},
        {"project_dir": "unused"},
        10000,
        2500,
        4,
    )

    assert captured["user_original_prompt"] == prompt
    assert captured["user_prompt"] == prompt
    assert captured["genre"] == "近未来都市悬疑"


def test_creative_card_floor_receives_original_prompt_and_infers_genre(monkeypatch):
    from core.creative_adaptive_engine import CreativeAdaptiveEngine
    from core.setting_card_manager import SettingCardManager

    prompt = "书名：雨夜修件人；题材：近未来都市悬疑；旧物修复师发现案件线索"
    engine = CreativeAdaptiveEngine(log_callback=lambda *_args, **_kwargs: None)
    captured = {}

    def capture_generation(**kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(engine, "generate_creative_settings", capture_generation)
    monkeypatch.setattr(
        "core.creative_adaptive_engine.get_creative_engine",
        lambda **_kwargs: engine,
    )
    manager = object.__new__(SettingCardManager)
    manager._log = lambda *_args, **_kwargs: None

    manager._floor_creative_generate(
        [], {"user_original_prompt": prompt}, "近未来都市悬疑", 5,
    )

    assert captured["user_input"] == prompt
    assert "都市" in captured["genres"]
    assert "悬疑" in captured["genres"]
