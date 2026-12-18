import pytest

from core.xiaoxi_engine.base import BaseProvider
from core.xiaoxi_engine.pipeline.response_parser import parse_result


@pytest.mark.parametrize("content", ["", "   \n\t  ", None])
def test_ok_result_rejects_blank_content(content):
    result = BaseProvider.ok_result(content, raw={"id": "r1"})

    assert result["success"] is False
    assert result["content"] == ""
    assert "空回复" in result["error"]
    assert result["raw"] == {"id": "r1"}


def test_ok_result_keeps_nonempty_content_and_usage():
    usage = {"total_tokens": 3}
    result = BaseProvider.ok_result("正文", usage=usage)

    assert result["success"] is True
    assert result["content"] == "正文"
    assert result["error"] == ""
    assert result["usage"] is usage


@pytest.mark.parametrize("raw", [
    {},
    {"choices": [{"message": {"content": ""}}]},
])
def test_parse_result_turns_empty_success_into_explicit_failure(raw):
    result = parse_result({"success": True, "content": "  ", "error": "", "raw": raw})

    assert result["success"] is False
    assert result["content"] == ""
    assert "空回复" in result["error"]
    assert result["raw"] == raw


def test_parse_result_recovers_content_from_raw_before_rejecting():
    raw = {"message": {"content": "从回执恢复的正文"}}
    result = parse_result({"success": True, "content": "", "error": "", "raw": raw})

    assert result["success"] is True
    assert result["content"] == "从回执恢复的正文"


@pytest.mark.parametrize("content", [
    {"text": "不是正文"},
    [{"type": "text", "text": "不是正文"}],
    0,
    False,
])
def test_non_string_content_is_contract_failure_not_python_repr(content):
    result = parse_result({"success": True, "content": content, "raw": {}})

    assert result["success"] is False
    assert result["content"] == ""
    assert "content" in result["error"]
    assert "repr" not in result["content"]


def test_non_string_raw_message_content_is_not_stringified_into_prose():
    raw = {"message": {"content": {"text": "异常结构"}}}
    result = parse_result({"success": True, "content": "", "raw": raw})

    assert result["success"] is False
    assert result["content"] == ""
    assert "content" in result["error"]


def test_parse_result_failure_content_and_error_contract_unchanged():
    result = parse_result({"success": False, "content": "错误正文", "error": "超时", "raw": {}})

    assert result["success"] is False
    assert result["content"] == ""
    assert result["error"] == "超时"
