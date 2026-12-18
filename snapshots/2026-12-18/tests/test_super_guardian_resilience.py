"""P317: Chinese name replacement, keyword forwarding and state healing contracts."""

from __future__ import annotations

import pytest

from core.super_guardian import SuperGuardian


def test_purge_replaces_chinese_name_inside_sentence():
    guardian = SuperGuardian()

    result = guardian.purge_hallucinations(
        "他看向沈知微，沈知微没有说话。", ["沈知微"], "林夏",
    )

    assert "沈知微" not in result
    assert result == "他看向林夏，林夏没有说话。"


def test_purge_preserves_ascii_name_inside_longer_word():
    guardian = SuperGuardian()

    result = guardian.purge_hallucinations("Tomorrow Tom left.", ["Tom"], "林夏")

    assert "Tomorrow" in result
    assert "林夏 left" in result


def test_purge_does_not_replace_blank_or_non_string_names():
    guardian = SuperGuardian()

    result = guardian.purge_hallucinations(
        "原文不变", [None, "", 7], "林夏",
    )

    assert result == "原文不变"


def test_safe_invoke_forwards_arbitrarily_named_var_keyword():
    guardian = SuperGuardian()

    def _target(**options):
        return options

    result = guardian.safe_invoke(_target, alpha=1, beta=2)

    assert result == {"alpha": 1, "beta": 2}


def test_safe_invoke_filters_unknown_keywords_without_var_keyword():
    guardian = SuperGuardian()

    def _target(alpha=0):
        return alpha

    assert guardian.safe_invoke(_target, alpha=3, unknown=9) == 3


def test_heal_state_ignores_blank_required_keys_without_llm():
    guardian = SuperGuardian()
    state = {"hero": "林夏"}

    result = guardian.heal_state(state, ["hero", None, "", 7])

    assert result is state
    assert result == {"hero": "林夏"}


def test_heal_state_accepts_non_string_context():
    guardian = SuperGuardian()
    guardian.llm_caller = lambda *_args, **_kwargs: {"content": '{"mood": "紧张"}'}

    result = guardian.heal_state({"hero": "林夏"}, ["mood"], context_prompt=None)

    assert result["mood"] == "紧张"


@pytest.mark.parametrize("raw", ['{"a": 1}', '```json\n{"a": 1}\n```', 'prefix {"a": 1} suffix'])
def test_heal_json_accepts_object_variants(raw):
    assert SuperGuardian().heal_json(raw, dict) == {"a": 1}
