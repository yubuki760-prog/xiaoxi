"""P346：立项准备度、LLM 清洗结果与最终反思对坏类型必须安全降级。"""

import json

from core.ai_controller_spec_extraction_mixin import AISpecExtractionMixin


class _FakeController(AISpecExtractionMixin):
    def __init__(self, parsed=None):
        self.parsed = parsed if parsed is not None else {}
        self.logs = []
        self.saved = []
        self.expanded = []
        self.outline_calls = 0

    def _log(self, message, level="INFO", *args, **kwargs):
        self.logs.append((level, str(message)))

    def _raise_if_cancelled(self, *args, **kwargs):
        return None

    def _safe_parse_json(self, raw):
        return self.parsed

    def _auto_generate_outline(self, task_plan, user_prompt):
        self.outline_calls += 1

    def _expand_inspiration(self, spec, user_prompt):
        self.expanded.append(spec)


def test_readiness_with_non_mapping_spec_still_reports_and_backtracks(tmp_path):
    ctrl = _FakeController()
    result = ctrl._check_readiness_and_backtrack({}, None, str(tmp_path), "写一个故事", outline_expected=False)
    assert result["ready"] is False
    assert result["missing"] == ["spec_core"]
    assert len(ctrl.expanded) == 1


def test_outline_json_list_is_invalid_not_attribute_error(tmp_path):
    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps([{"chapter": 1}]), encoding="utf-8")
    ctrl = _FakeController()
    result = ctrl._check_readiness_and_backtrack({}, {"genre": "悬疑"}, str(tmp_path), "提示", outline_expected=True)
    assert "outline" in result["missing"]
    assert ctrl.outline_calls == 1


def test_cleaned_lists_and_strings_non_mapping_are_ignored():
    ctrl = _FakeController()
    spec = {"genre": "悬疑", "writing_style": "冷峻", "setting_cards": [{"name": "a"}]}
    ctrl._merge_llm_cleaned_fields(spec, {"lists": [], "strings": None}, {"writing_style"})
    assert spec["genre"] == "悬疑"
    assert spec["writing_style"] == "冷峻"


def test_final_reflection_ignores_non_list_patches_and_non_dict_result(tmp_path, monkeypatch):
    ctrl = _FakeController(parsed={"has_issues": True, "patches": "not-a-list"})
    monkeypatch.setattr(ctrl, "_single_pass_reflection", lambda *a, **k: ctrl.parsed)
    ctrl._final_reflection_and_patch({}, {}, str(tmp_path))
    patch_file = tmp_path / "system" / "reflections" / "logic_patch.json"
    assert not patch_file.exists()

    ctrl2 = _FakeController(parsed=["not", "an", "object"])
    monkeypatch.setattr(
        "core.ai_controller_spec_extraction_mixin.call_ollama_safe",
        lambda *a, **k: {"success": False, "content": ""},
        raising=False,
    )
    monkeypatch.setattr(
        "core.config.call_ollama_safe",
        lambda *a, **k: {"success": False, "content": ""},
    )
    assert ctrl2._single_pass_reflection({}, {}, str(tmp_path)) == {}


def test_reflection_compression_handles_bad_plan_and_card_fields():
    ctrl = _FakeController()
    compressed = ctrl._compress_spec_for_reflection(
        {"setting_cards": [None, {"entity_type": None, "name": None, "summary": 7}] * 6},
        {},
    )
    assert compressed["setting_cards_count"] == 12
    assert "None" not in json.dumps(compressed["setting_cards_summary"], ensure_ascii=False)

    plan = ctrl._compress_task_plan_for_reflection({"volumes": [None, {"title": "第一卷"}], "core_details": "bad"})
    assert plan["volumes"] == [{"title": "第一卷", "chapter_range": ""}]
    assert plan["core_details"] == "bad"


def test_staged_reflection_non_dict_card_summary_does_not_crash(monkeypatch):
    ctrl = _FakeController()
    compressed_spec = {"setting_cards_summary": []}
    compressed_plan = {"main_character": "主角"}
    monkeypatch.setattr(
        "core.ai_controller_spec_extraction_mixin._staged_review_focus_area",
        lambda c, area: [],
    )
    result = ctrl._staged_reflection(compressed_spec, compressed_plan, ".")
    assert result == {"has_issues": False, "patches": []}
