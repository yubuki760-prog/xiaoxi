import json

import pytest

from core.json_utils import extract_json_from_text, safe_json_loads


def test_fences_inside_valid_json_string_are_preserved():
    payload = {
        "content": "先看示例：\n```python\nprint('保留我')\n```\n结束。",
        "nested": {"code": "```json\n{\"keep\": true}\n```"},
    }
    text = "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"

    assert extract_json_from_text(text) == payload


def test_trailing_comma_repair_ignores_commas_inside_strings():
    expected = {"content": "编号 a, ] 不是数组结束，b, } 也不是对象结束", "items": [1, 2]}
    text = '说明\n{"content": "编号 a, ] 不是数组结束，b, } 也不是对象结束", "items": [1, 2,],}\n结束'

    assert extract_json_from_text(text) == expected


def test_standard_fenced_json_with_trailing_comma_still_parses():
    assert extract_json_from_text('```json\n{"items": [1, 2,],}\n```') == {"items": [1, 2]}


@pytest.mark.parametrize("text", ["", "   ", None, "not json"])
def test_invalid_inputs_remain_none(text):
    assert extract_json_from_text(text) is None


def test_safe_json_loads_uses_default_for_non_json_text():
    assert safe_json_loads("not json", default={}) == {}
    assert safe_json_loads('"not json"', default={}) == "not json"
