"""P318: prompt binding must follow the handler's real signature and prompt name."""

from __future__ import annotations

import pytest

from core.routing_contract import ActionRequest, bind_handler_arguments, invoke_handler

REQUEST = ActionRequest(prompt="写一章", action="writing.next", params={"chapter": 2})


def test_keyword_only_prompt_named_prompt_is_accepted():
    def handler(*, prompt):
        return prompt

    args, kwargs, label = bind_handler_arguments(handler, REQUEST)

    assert args == ()
    assert kwargs == {"prompt": "写一章"}
    assert label == "prompt_only"


def test_keyword_only_prompt_after_optional_config_is_accepted():
    def handler(*, params=None, user_prompt):
        return user_prompt, params

    args, kwargs, _ = bind_handler_arguments(handler, REQUEST, requires_params=True)

    assert args == ()
    assert kwargs["user_prompt"] == "写一章"
    assert kwargs["params"] == {"chapter": 2}


def test_positional_prompt_after_leading_params_is_not_misbound():
    def handler(prefix, user_prompt):
        return prefix, user_prompt

    with pytest.raises(TypeError):
        bind_handler_arguments(handler, REQUEST)


def test_first_parameter_named_prompt_keyword_only_is_not_duplicated():
    def handler(*, prompt, params=None):
        return prompt

    outcome = invoke_handler(handler, REQUEST, requires_params=True)

    assert outcome.ok is True
    assert outcome.result == "写一章"


def test_existing_user_prompt_positional_binding_unchanged():
    def handler(user_prompt, params=None):
        return user_prompt, params

    args, kwargs, label = bind_handler_arguments(handler, REQUEST, requires_params=True)

    assert args == ("写一章",)
    assert kwargs["params"] == {"chapter": 2}
    assert label == "params+generation_mode" or label == "named_fields"
