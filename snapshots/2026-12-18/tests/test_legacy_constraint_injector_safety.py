"""Malformed unrelated messages must not suppress system constraint injection."""

from __future__ import annotations

from typing import Any, cast

from core.xiaoxi_engine.pipeline.constraint_injector import inject_constraints


def test_non_dict_message_before_system_is_skipped():
    messages = cast(list[dict[str, Any]], [
        cast(Any, None),
        {"role": "user", "content": "写第三章"},
        {"role": "system", "content": "原系统提示"},
    ])

    result = inject_constraints(messages, "禁令", "用户原文")

    assert result[0] is None
    assert result[1]["content"] == "写第三章"
    assert result[2]["content"].startswith("禁令\n\n用户原文\n\n原系统提示")


def test_non_dict_message_without_system_does_not_crash():
    messages = cast(list[dict[str, Any]], [cast(Any, "bad"), {"role": "user", "content": "写"}])

    result = inject_constraints(messages, "禁令", "")

    assert result == messages


def test_first_system_message_is_only_injected_once():
    messages = [
        {"role": "system", "content": "first"},
        {"role": "system", "content": "second"},
    ]

    inject_constraints(messages, "CB", "UB")

    assert messages[0]["content"].startswith("CB\n\nUB\n\nfirst")
    assert messages[1]["content"] == "second"


def test_non_dict_system_content_is_stringified_without_none_literal():
    messages = [{"role": "system", "content": None}]

    inject_constraints(messages, "CB", "UB")

    assert messages[0]["content"] == "CB\n\nUB\n\n"


def test_empty_blocks_keep_identity():
    messages = [{"role": "system", "content": "first"}]

    result = inject_constraints(messages)

    assert result is messages
    assert messages[0]["content"] == "first"
