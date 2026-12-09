"""AC-13：默认不提高玩梗/神人/自动调用/学习/云参考，显式授权才可覆盖。"""
from __future__ import annotations

import builtins
import json
from pathlib import Path

from core import prose_preference_policy as policy
from core.prose_cold_reader import ColdReadRequest, read_prose_cold

ROOT = Path(__file__).resolve().parent.parent


def test_defaults_are_conservative_and_genre_cannot_upgrade():
    settings = policy.resolve_settings({})
    assert settings.cold_read_enabled is True
    assert settings.cold_read_auto is False
    assert settings.auto_revision_mode == "off"
    assert settings.project_learning is False
    assert settings.cloud_reference_consent is False
    assert settings.meme_policy == "minimal"
    assert settings.comedy_archetype == "natural"
    inferred = policy.resolve_settings(
        {}, genre="搞笑", inferred_humor="playful", project_tags=["神人", "无敌流"],
    )
    assert inferred.meme_policy == "minimal"
    assert inferred.comedy_archetype == "natural"


def test_explicit_author_or_project_override_is_scoped():
    author = {"meme_policy": "moderate", "comedy_archetype": "strong_absurd"}
    settings = policy.resolve_settings({}, author_directive=author)
    assert settings.meme_policy == "moderate"
    assert settings.comedy_archetype == "strong_absurd"
    project = {"meme_policy": "none", "cold_read_auto": True}
    overridden = policy.resolve_settings(project, genre="搞笑")
    assert overridden.meme_policy == "none"
    assert overridden.cold_read_auto is True
    assert overridden.auto_revision_mode == "off"


def test_project_settings_roundtrip_uses_same_short_keys(tmp_path):
    saved = policy.save_project_overrides(tmp_path, {
        "project_learning": True, "cold_read_auto": True,
        "meme_policy": "none", "unknown_future_key": "ignored",
    })
    assert "unknown_future_key" not in saved
    loaded = policy.load_project_overrides(tmp_path)
    settings = policy.resolve_settings(project_dir=tmp_path)
    assert loaded["project_learning"] is True
    assert settings.project_learning is True
    assert settings.cold_read_auto is True
    assert settings.meme_policy == "none"


def test_auto_cold_read_gate_requires_explicit_opt_in():
    calls = []
    request = ColdReadRequest(text="他推开门。她坐在窗边。", project_id="p1")
    blocked = read_prose_cold(
        request, model_call=lambda *a, **k: calls.append(1),
        trigger="after_generation", settings=policy.resolve_settings({}),
    )
    assert blocked["status"] == "not_evaluated"
    assert blocked["reason"] == "automatic_cold_read_disabled"
    assert blocked["model_calls"] == 0 and calls == []

    allowed = read_prose_cold(
        request, model_call=lambda *a, **k: {"findings": []},
        trigger="explicit", settings=policy.resolve_settings({}),
    )
    assert allowed["status"] == "no_findings"


def test_cloud_reference_requires_consent_but_local_text_still_works():
    seen = []
    request = ColdReadRequest(
        text="他推开门。", project_id="p1",
        reference_contexts=["作者授权参考原文：他没有回头。"],
        model_is_cloud=True,
    )
    result = read_prose_cold(
        request, model_call=lambda messages, **k: seen.append(messages) or {"findings": []},
        trigger="explicit", settings=policy.resolve_settings({}),
    )
    assert result["status"] == "no_findings"
    prompt = seen[0][-1]["content"]
    assert "作者授权参考原文" not in prompt
    assert "他推开门" in prompt
    assert "reference_omitted_cloud_consent_required" in result["warnings"]

    read_prose_cold(
        request, model_call=lambda messages, **k: seen.append(messages) or {"findings": []},
        trigger="explicit", settings=policy.resolve_settings({"cloud_reference_consent": True}),
    )
    assert "作者授权参考原文" in seen[-1][-1]["content"]


def test_learning_disabled_has_no_preference_writer(tmp_path):
    assert policy.preference_learning_allowed({}, project_dir=tmp_path) is False
    assert list(tmp_path.glob("prose_preferences.jsonl")) == []
    assert policy.preference_learning_allowed(
        {"project_learning": True}, project_dir=tmp_path,
    ) is True


def test_strong_absurd_project_setting_reaches_chapter_prompt(tmp_path):
    from core.chapter_prompt_context_mixin import ChapterPromptContextMixin

    policy.save_project_overrides(tmp_path, {"comedy_archetype": "strong_absurd"})
    owner = object.__new__(ChapterPromptContextMixin)
    parts = []
    owner._bcp_project_guidance({"project_dir": str(tmp_path)}, "都市", parts, 2)
    block = "\n".join(parts)
    assert "strong_absurd" not in block
    assert "动机" in block and "实力规则" in block
    assert "配角合理反应" in block and "后果" in block and "主线推进" in block

    policy.save_project_overrides(tmp_path, {"comedy_archetype": "natural"})
    natural_parts = []
    owner._bcp_project_guidance({"project_dir": str(tmp_path)}, "都市", natural_parts, 2)
    assert all("实力规则" not in part for part in natural_parts)


def test_strong_absurd_project_setting_reaches_outline_requirements(tmp_path):
    from core.outline_manager import OutlineManager

    policy.save_project_overrides(tmp_path, {"comedy_archetype": "strong_absurd"})
    owner = OutlineManager()
    owner._load_project_plan_for_constraints = lambda _project_dir: {}
    owner._resolve_setting_ledger = lambda *args: {}
    owner._collect_integrity_guardrail = lambda *args: {"conflicts": [], "warnings": []}
    packet = owner._build_outline_constraint_packet(
        {"project_dir": str(tmp_path), "title": "测试"}, str(tmp_path),
    )
    requirements = "\n".join(packet["writing_requirements"])
    assert "动机" in requirements and "实力规则" in requirements
    assert "配角合理反应" in requirements and "后果" in requirements

    policy.save_project_overrides(tmp_path, {"comedy_archetype": "natural"})
    natural_packet = owner._build_outline_constraint_packet(
        {"project_dir": str(tmp_path), "title": "测试"}, str(tmp_path),
    )
    assert all("实力规则" not in item for item in natural_packet["writing_requirements"])


def test_strong_absurd_task_override_and_outline_fallback_share_rule(tmp_path):
    from core.chapter_prompt_context_mixin import ChapterPromptContextMixin
    from core.reasoning_engine import ReasoningEngine

    owner = object.__new__(ChapterPromptContextMixin)
    parts = []
    owner._bcp_project_guidance(
        {"project_dir": str(tmp_path), "comedy_archetype": "strong_absurd"},
        "都市", parts, 2,
    )
    assert any("配角合理反应" in part for part in parts)

    engine = object.__new__(ReasoningEngine)
    contract = engine._re_outline_contract({
        "project_dir": str(tmp_path), "comedy_archetype": "strong_absurd",
    })
    assert "动机" in contract and "实力规则" in contract
    assert "配角合理反应" in contract and "后果" in contract


def test_all_policy_config_keys_are_registered_in_defaults():
    from tools.config_audit import _config_literals

    managed, _, _ = _config_literals()
    defaults = json.loads((ROOT / "core" / "config_defaults.json").read_text(encoding="utf-8"))
    registered = set(defaults["config_py"])
    for name in policy.CONFIG_DEFAULTS:
        assert name in managed, f"{name} 必须是 config.py 可管理标量"
        assert name in registered, f"{name} 必须登记 config_defaults.json"


def test_invalid_project_settings_do_not_depend_on_local_json_import(
    tmp_path, monkeypatch,
):
    settings_dir = tmp_path / "system"
    settings_dir.mkdir()
    (settings_dir / "prose_settings.json").write_text("{bad", encoding="utf-8")
    real_import = builtins.__import__

    def block_local_json(name, *args, **kwargs):
        if name == "json":
            raise ImportError("simulated optional import failure")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", block_local_json)

    assert policy.load_project_overrides(tmp_path) == {}
