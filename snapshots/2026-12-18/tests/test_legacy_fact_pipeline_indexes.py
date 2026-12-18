"""Verification indexes must survive kind-based prompt grouping."""

from __future__ import annotations

from core import fact_pipeline as fp

CONTENT = "李默握紧青锋剑。青锋剑应声崩断。"


def _claim(content: str, kind: str = "character_entry") -> dict[str, object]:
    return {
        "kind": kind,
        "subject": "李默",
        "type": "成长" if kind == "character_entry" else "伏笔",
        "content": content,
        "evidence": "",
        "chapter": 5,
    }


def _llm(reply):
    return lambda **_kwargs: {"success": True, "content": reply}


def test_grouped_prompt_uses_original_claim_indexes():
    claims = [
        _claim("角色一"),
        _claim("伏笔", "hook"),
        _claim("角色二"),
    ]
    reply = [{"index": 2, "verdict": "drop", "reason": "角色二证据不足"}]

    result = fp.verify_claims(claims, CONTENT, _llm(reply))

    assert [claims[index]["content"] for index in result["kept"]] == ["角色一", "伏笔"]
    assert result["dropped"][0]["claim"]["content"] == "角色二"


def test_prompt_displays_original_index_for_each_kind():
    claims = [_claim("角色一"), _claim("伏笔", "hook"), _claim("角色二")]

    prompt = fp.build_batch_verify_prompt(claims, CONTENT)

    assert "0. 主体=李默" in prompt
    assert "1. 主体=李默" in prompt
    assert "2. 主体=李默" in prompt
