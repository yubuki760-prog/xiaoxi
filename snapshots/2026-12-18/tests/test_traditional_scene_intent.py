"""传统分卷大纲链的可选场景表达字段：显式产出才保存，不补默认值。"""

from core.outline_traditional_generator_mixin import OutlineTraditionalGeneratorMixin


class _Host(OutlineTraditionalGeneratorMixin):
    def __init__(self):
        self.prompts = []

    def _log(self, *args, **kwargs):
        pass

    def _gho_is_valid_volume_outline(self, vol_data, expected):
        return False

    def _gho_safe_call_llm_json(self, messages, **kwargs):
        self.prompts.append(messages[-1]["content"])
        return {"success": False}

    def _atomic_write_json(self, path, data):
        import json

        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)


def test_three_traditional_prompts_expose_optional_scene_fields():
    host = _Host()
    host._ghot_compact_regen([], 1, 1, "书", "主角", "约束", "都市", "sys", 100)
    compact_prompt = host.prompts[-1]
    host._ghot_final_regen([], 1, 1, 1, "书", "约束", "sys", 100)
    final_prompt = host.prompts[-1]
    host._ghot_llm_three_rounds(
        1, 1, 1, 1, "书", "都市", "主角", "约束",
        {"name": "第一卷"}, {"core_conflict": ""}, [], None,
    )
    main_prompt = host.prompts[2]

    for prompt in (compact_prompt, final_prompt, main_prompt):
        assert "scene_purpose" in prompt
        assert "narrative_distance" in prompt
        assert "expression_intensity" in prompt
        assert "可选" in prompt or "确有表达需要" in prompt


def test_normalize_keeps_valid_fields_and_removes_invalid_or_missing(tmp_path):
    import json

    host = _Host()
    vol_file = tmp_path / "volume.json"
    data = [
        {
            "title": "第一章", "summary": "真实概要",
            "scene_purpose": "让两人交换证据并改变信任关系",
            "narrative_distance": "贴近人物", "expression_intensity": "克制",
        },
        {
            "title": "第二章", "summary": "真实概要",
            "scene_purpose": "   ", "narrative_distance": "随机视角",
            "expression_intensity": 99,
        },
        {"title": "第三章", "summary": "真实概要"},
    ]

    result = host._ghot_normalize_and_save(data, 1, 3, 1, "hash", str(vol_file))

    assert result[0]["scene_purpose"] == "让两人交换证据并改变信任关系"
    assert result[0]["narrative_distance"] == "贴近人物"
    assert result[0]["expression_intensity"] == "克制"
    for key in ("scene_purpose", "narrative_distance", "expression_intensity"):
        assert key not in result[1]
        assert key not in result[2]
    saved = json.loads(vol_file.read_text(encoding="utf-8"))
    assert saved == result
