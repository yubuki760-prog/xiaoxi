"""JSON schema → llama.cpp response_format 语法级强制键名 单测（Batch 1）。

根因（P1-A2 三级级联全兜底）：`enforce_json=True` 仅下发 `format="json"`，
只约束 JSON 语法、不约束键名；qwen3.5 确定性用自造键名（concept_summary 等），
缺 MASTER_OUTLINE_REQUIRED_FIELDS 5 键 → 3/3 重试全败 → 规则模板兜底。

修复契约（transport）：
  - llm_utils.call_ollama_json(..., json_schema=S) → 把 S 装进 format，
    下发 `format={"type":"json_object","schema":S}`，且不再裸透传 json_schema；
  - 无 schema 时保持 `format="json"`（回归护栏）；
  - local_gguf_provider.build_response_format 映射：
      "json"                            → {"type": "json_object"}
      {"type":"json_object","schema":S} → {"type":"json_object","schema":S}
    （schema 建 GBNF 语法失败时 lib 静默回落纯 JSON，故引擎侧字段校验仍保留做纵深防御）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.xiaoxi_engine.providers.local_gguf_provider import (  # noqa: E402
    build_response_format,
)

SCHEMA = {
    "type": "object",
    "properties": {
        "core_conflict": {"type": "string"},
        "pacing_strategy": {"type": "string"},
    },
    "required": ["core_conflict", "pacing_strategy"],
}


# ---------------------------------------------------------------------------
# Provider 映射：纯函数 build_response_format
# ---------------------------------------------------------------------------
def test_provider_plain_json_maps_to_json_object():
    """format="json" 仍只约束 JSON 语法（回归护栏）。"""
    assert build_response_format("json") == {"type": "json_object"}


def test_provider_schema_dict_maps_to_response_format_with_schema():
    """format 带 schema 时必须把 schema 原样带进 response_format（GBNF 强制键名）。"""
    fmt = {"type": "json_object", "schema": SCHEMA}
    assert build_response_format(fmt) == {"type": "json_object", "schema": SCHEMA}


def test_provider_dict_without_schema_degrades_to_json_object():
    """dict 但无 schema → 退回纯 JSON 语法，不带 schema 键。"""
    assert build_response_format({"type": "json_object"}) == {"type": "json_object"}


def test_provider_unknown_format_returns_none():
    """不认识的 format 值返回 None，不误注入 response_format。"""
    assert build_response_format(None) is None
    assert build_response_format("yaml") is None


# ---------------------------------------------------------------------------
# llm_utils 传输：json_schema → format dict，不裸透传
# ---------------------------------------------------------------------------
def _capture_call(monkeypatch):
    """打桩 call_ollama_safe，捕获 kwargs，返回可解析 JSON。"""
    captured = {}

    def fake_call_ollama_safe(**kwargs):
        captured.update(kwargs)
        return {"success": True, "content": '{"ok": 1}'}

    import core.llm_utils as llm_utils
    monkeypatch.setattr(llm_utils, "call_ollama_safe", fake_call_ollama_safe)
    return captured


def test_llm_utils_json_schema_becomes_format_dict(monkeypatch):
    """call_ollama_json(json_schema=S) 应把 S 装进 format，且不裸透传 json_schema。"""
    captured = _capture_call(monkeypatch)
    from core.llm_utils import call_ollama_json

    resp = call_ollama_json(
        messages=[{"role": "system", "content": "输出 JSON"}, {"role": "user", "content": "x"}],
        json_schema=SCHEMA,
        enforce_json=True,
    )
    assert resp.get("success") is True
    assert captured.get("format") == {"type": "json_object", "schema": SCHEMA}
    assert "json_schema" not in captured


def test_llm_utils_no_schema_keeps_format_json(monkeypatch):
    """无 json_schema 时保持 format="json"（回归护栏）。"""
    captured = _capture_call(monkeypatch)
    from core.llm_utils import call_ollama_json

    call_ollama_json(
        messages=[{"role": "system", "content": "输出 JSON"}, {"role": "user", "content": "x"}],
        enforce_json=True,
    )
    assert captured.get("format") == "json"


# ---------------------------------------------------------------------------
# Batch 2：引擎三调用点的 schema builder —— 解码期强制各级 REQUIRED 键非空
# ---------------------------------------------------------------------------
def test_master_schema_required_covers_all_master_fields():
    """Master schema 的 required 必须覆盖 MASTER_OUTLINE_REQUIRED_FIELDS 全部 5 键。"""
    from core.hierarchical_outline_engine import (
        MASTER_OUTLINE_REQUIRED_FIELDS,
        build_master_outline_schema,
    )

    schema = build_master_outline_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == set(MASTER_OUTLINE_REQUIRED_FIELDS)
    # 每个必需顶层键都必须在 properties 里有定义（否则 GBNF 无法产出该键）
    for field in MASTER_OUTLINE_REQUIRED_FIELDS:
        assert field in schema["properties"]


def test_master_schema_top_objects_non_empty():
    """Master 顶层 dict/array 类型字段须能保证非空（_validate_required_fields 要求 len>0）。"""
    from core.hierarchical_outline_engine import build_master_outline_schema

    schema = build_master_outline_schema()
    props = schema["properties"]
    # volume_plan 必须是非空数组
    assert props["volume_plan"]["type"] == "array"
    assert props["volume_plan"].get("minItems", 0) >= 1
    # 四个对象字段须各有必需子键（保证对象非空 dict）
    for obj_field in ("core_conflict", "pacing_strategy", "thematic_arc", "narrative_structure"):
        sub = props[obj_field]
        assert sub["type"] == "object"
        assert len(sub.get("required", [])) >= 1, f"{obj_field} 需至少一个必需子键以保证非空"


def test_volume_schema_required_covers_all_volume_fields():
    """卷纲 schema 的 required 必须覆盖 VOLUME_OUTLINE_REQUIRED_FIELDS 全部 6 键。"""
    from core.hierarchical_outline_engine import (
        VOLUME_OUTLINE_REQUIRED_FIELDS,
        build_volume_outline_schema,
    )

    schema = build_volume_outline_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == set(VOLUME_OUTLINE_REQUIRED_FIELDS)
    for field in VOLUME_OUTLINE_REQUIRED_FIELDS:
        assert field in schema["properties"]


def test_volume_schema_arrays_non_empty():
    """卷纲的 key_milestones / character_arcs 须为非空数组。"""
    from core.hierarchical_outline_engine import build_volume_outline_schema

    props = build_volume_outline_schema()["properties"]
    for arr_field in ("key_milestones", "character_arcs"):
        assert props[arr_field]["type"] == "array"
        assert props[arr_field].get("minItems", 0) >= 1


def test_chapter_schema_requires_non_empty_chapters_array():
    """章纲 schema 顶层必须强制 chapters 为非空数组（调用点查 content["chapters"]）。"""
    from core.hierarchical_outline_engine import build_chapter_outline_schema

    schema = build_chapter_outline_schema()
    assert schema["type"] == "object"
    assert "chapters" in schema["required"]
    chapters = schema["properties"]["chapters"]
    assert chapters["type"] == "array"
    assert chapters.get("minItems", 0) >= 1
    # 每章 item 须含 chapter_num/title/summary（与 prompt 产出结构一致）
    item_required = set(chapters["items"].get("required", []))
    assert {"chapter_num", "title", "summary"} <= item_required


def test_chapter_schema_allows_optional_scene_intent_without_forcing_form():
    from core.hierarchical_outline_engine import build_chapter_outline_schema

    item = build_chapter_outline_schema()["properties"]["chapters"]["items"]
    props = item["properties"]
    assert {"scene_purpose", "narrative_distance", "expression_intensity"} <= set(props)
    assert not ({"scene_purpose", "narrative_distance", "expression_intensity"} & set(item["required"]))
    assert props["narrative_distance"]["enum"] == [
        "贴近人物", "贴近主角", "多角色近距", "中距叙述", "冷静旁观", "说书感", "全知",
    ]
    assert props["expression_intensity"]["enum"] == ["克制", "均衡", "适中", "浓烈"]


def test_chapter_clean_preserves_valid_scene_intent_and_drops_invalid_values():
    from core.hierarchical_outline_engine import HierarchicalOutlineOrchestrator

    engine = HierarchicalOutlineOrchestrator()
    valid = {
        "chapter_num": 1, "title": "对峙", "summary": "两人交换证据",
        "scene_purpose": "逼对方交出账本，同时暴露主角的真实立场",
        "narrative_distance": "贴近人物", "expression_intensity": "克制",
    }
    invalid = {
        "chapter_num": 2, "title": "转场", "summary": "次日出发",
        "scene_purpose": 123, "narrative_distance": "全知但胡乱填写",
        "expression_intensity": "极其浓烈且不合枚举",
    }
    cleaned = engine._clean_chapter_batch([valid, invalid], 1, 2, 1)
    assert cleaned[0]["scene_purpose"] == valid["scene_purpose"]
    assert cleaned[0]["narrative_distance"] == "贴近人物"
    assert cleaned[0]["expression_intensity"] == "克制"
    assert "scene_purpose" not in cleaned[1]
    assert "narrative_distance" not in cleaned[1]
    assert "expression_intensity" not in cleaned[1]


def test_chapter_prompt_describes_optional_scene_intent():
    from core import hierarchical_outline_engine as hoe

    captured = []
    engine = hoe.HierarchicalOutlineOrchestrator()
    engine._call_ollama_json = lambda **kwargs: captured.append(kwargs) or {
        "success": True,
        "content": {"chapters": [{"chapter_num": 1, "title": "章", "summary": "概要"}]},
    }
    engine._stats = {"llm_calls": 0, "llm_failures": 0}
    chapters = engine._generate_chapters_for_volume(
        1, {}, 1, 1,
        {"complexity_level": "medium", "constraint_text": "", "genre": "现实",
         "title": "测试", "main_character": "主角"}, [],
    )
    assert len(chapters) == 1
    prompt = captured[0]["messages"][1]["content"] + captured[0]["messages"][0]["content"]
    assert "scene_purpose" in prompt and "narrative_distance" in prompt
    assert "expression_intensity" in prompt
    assert "可选" in prompt
