"""P344: chat support must handle malformed model results without losing history."""

from __future__ import annotations

import threading

from core import ai_controller_chat_support as chat


class _Controller:
    def __init__(self):
        self._conversation_lock = threading.RLock()
        self.conversation_history = []
        self.max_history_length = 50
        self.logs = []
        self.saved = 0

    def _log(self, msg, level="INFO"):
        self.logs.append(msg)

    def _ensure_conversation_size(self):
        pass

    def _save_conversation_history(self):
        self.saved += 1


def test_build_messages_filters_bad_history_rows_and_bad_prompt():
    controller = _Controller()
    controller.conversation_history = [None, "bad", {"role": "user", "content": "你好"}]

    messages = chat._chat_build_messages(controller, "system", None, None)

    assert messages[0] == {"role": "system", "content": "system"}
    assert messages[1] == {"role": "user", "content": "你好"}
    assert messages[-1] == {"role": "user", "content": ""}


def test_continue_truncated_none_result_or_text_is_safe():
    controller = _Controller()

    assert chat._chat_continue_truncated(controller, None, None, [], 1, 1) == ""
    assert chat._chat_continue_truncated(controller, "bad", "正文", [], 1, 1) == "正文"


def test_failure_notice_non_mapping_result_and_bad_remain():
    controller = _Controller()

    error = chat._chat_failure_notice(controller, None, 0, None)

    assert error
    assert controller.logs


def test_record_success_none_prompt_and_text_persists_strings():
    controller = _Controller()
    controller.training = type("T", (), {"record_session": lambda *a: None})()

    chat._chat_record_success(controller, None, None, "neutral")

    assert controller.conversation_history == [
        {"role": "user", "content": ""},
        {"role": "assistant", "content": ""},
    ]
    assert controller.saved == 1


def test_cooldown_bad_result_does_not_wait():
    controller = _Controller()

    handled, count = chat._chat_cooldown_wait(controller, None, 0, 2, 10)

    assert handled is False
    assert count == 0
