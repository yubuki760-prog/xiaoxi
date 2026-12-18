from __future__ import annotations

import ast
from pathlib import Path

import pytest

from core.context_knowledge_injection_mixin import ContextKnowledgeInjectionMixin


class _Builder(ContextKnowledgeInjectionMixin):
    def _log(self, message: str, level: str = "INFO", *args, **kwargs) -> None:
        return None


def test_ledger_non_list_collections_become_empty_payload_lists():
    builder = _Builder()
    ledger = {
        "setting_cards": 123,
        "surface_settings": "bad",
        "deep_settings": {"bad": True},
        "writing_requirements": None,
        "user_rejections": 42,
        "generation_policy": {},
    }

    payload = builder._fssc_payload_settings(ledger, {})

    for key in ("setting_cards", "surface_settings", "deep_settings", "writing_requirements", "user_rejections"):
        assert payload[key] == []
    assert payload["generation_policy"] == {}


def test_non_mapping_generation_policy_does_not_abort_context_payload():
    builder = _Builder()

    payload = builder._fssc_payload_settings(
        {"generation_policy": ["bad"], "surface_settings": ["事实"]}, {},
    )

    assert payload["generation_policy"] == {}
    assert payload["supplement_boundary"] == ""
    assert payload["surface_settings"] == ["事实"]


def test_semantic_rules_non_list_values_are_normalized_without_losing_scalar_rule():
    builder = _Builder()
    rules = {
        "surface_settings_must_follow": "必须遵守表层事实",
        "deep_settings_reveal_boundary": None,
        "writing_requirements": {"bad": True},
        "user_rejections": ["不要后宫"],
        "supplement_boundary": "不得覆盖用户设定",
    }

    payload = builder._fssc_payload_settings({}, rules)

    assert payload["surface_settings"] == ["必须遵守表层事实"]
    assert payload["deep_settings"] == []
    assert payload["writing_requirements"] == [{"bad": True}]
    assert payload["user_rejections"] == ["不要后宫"]
    assert payload["supplement_boundary"] == "不得覆盖用户设定"


@pytest.mark.parametrize("name", [
    "context_character_lines_mixin",
    "context_external_injection_mixin",
    "context_knowledge_injection_mixin",
])
def test_context_mixins_do_not_import_builder(name):
    path = Path(__file__).resolve().parents[1] / "core" / f"{name}.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = {
        "." * node.level + (node.module or "")
        for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    }
    assert "core.context_builder" not in modules
    assert ".context_builder" not in modules


def test_robust_json_reader_handles_missing_and_corrupt_files(tmp_path):
    from core.context_state_bridge import robust_read_json

    assert robust_read_json(str(tmp_path / "missing.json")) is None
    broken = tmp_path / "broken.json"
    broken.write_text("{broken", encoding="utf-8")
    assert robust_read_json(str(broken)) is None
    valid = tmp_path / "valid.json"
    valid.write_text('{"chapter": 3}', encoding="utf-8")
    assert robust_read_json(str(valid)) == {"chapter": 3}


def test_cross_work_fusion_uses_shared_genre_singleton(monkeypatch):
    import core.genre_awareness as genre_module
    from core.context_external_injection_mixin import ContextExternalInjectionMixin

    class Genre:
        def get_fusion_template(self, genre):
            return f"共享题材模板:{genre}"

    monkeypatch.setattr(genre_module, "_get_ga", lambda: Genre())
    text = ContextExternalInjectionMixin()._inject_cross_work_fusion("都市")
    assert "共享题材模板:都市" in text
