"""AC-10：聊天高置信写作短语必须与 GUI/CLI 走同一命令服务。"""
from __future__ import annotations

import pytest

from core.writing_chat_command_route import match_chat_command, route_chat_writing_command


@pytest.mark.parametrize(("text", "command_id", "args"), [
    ("写下一章", "writing.chapter", {}),
    ("把剩下全部写完", "writing.remaining", {"end": 40, "requested_end": 40}),
    ("全本生成", "writing.full", {"end": 40, "requested_end": 40}),
    ("停止任务", "task.stop", {}),
    ("继续任务", "task.resume", {}),
    ("全书终审", "audit.full", {}),
    ("把小说导出成 TXT", "book.export", {"format": "txt"}),
    ("换一本书", "project.list", {}),
    ("查看次级产出", "results.show", {"filter": "secondary"}),
])
def test_phrase_matrix_matches_single_command(text, command_id, args):
    match = match_chat_command(text, total_chapters=40)
    assert match is not None
    assert match.command_id == command_id
    assert match.args == args


@pytest.mark.parametrize("text", ["你好，今天心情怎么样", "帮我修改这段人物对话", "继续设定主角的背景"])
def test_non_command_chat_is_not_intercepted(text):
    assert match_chat_command(text, total_chapters=40) is None


def test_ambiguous_multiple_intents_are_not_executed():
    text = "先停止任务然后导出小说"
    assert match_chat_command(text, total_chapters=40) is None


def test_route_returns_confirmation_without_generating():
    class Controller:
        def __init__(self):
            self.calls = []

        def execute_writing_command(self, command_id, **kwargs):
            self.calls.append((command_id, kwargs))
            return {"ok": False, "status": "confirmation_required", "message": "请确认"}

    controller = Controller()
    hit, result = route_chat_writing_command(controller, "全本生成", total_chapters=40)
    assert hit is True
    assert result is not None
    assert result["status"] == "confirmation_required"
    command_id, kwargs = controller.calls[0]
    assert command_id == "writing.full"
    assert kwargs["confirmed"] is False
    assert kwargs["end"] == 40


def test_controller_context_failure_falls_through_to_legacy_chat(monkeypatch):
    from core.ai_controller_routing_helpers import _ask_ai_pre_intent_routes

    class Broken:
        def get_current_writing_context(self):
            message = "broken workspace"
            raise RuntimeError(message)

        def _log(self, *_args, **_kwargs):
            return None

    monkeypatch.setattr(
        "core.ai_controller_routing_helpers._pre_intent_demand_route",
        lambda *_args, **_kwargs: None,
    )
    hit, value = _ask_ai_pre_intent_routes(Broken(), "你好")
    assert hit is False
    assert value is None


def test_invalid_chapter_total_does_not_block_simple_command():
    from core.writing_chat_command_route import pre_intent_route

    class Controller:
        def get_current_writing_context(self):
            return {"project": {"chapters_total": "40章"}}

        def execute_writing_command(self, command_id, **kwargs):
            assert command_id == "task.stop"
            return {"status": "ok", "message": "已停止"}

    routed, payload = pre_intent_route(Controller(), "停止任务")
    assert routed is True
    assert payload is not None
    assert payload["writing_command"]["status"] == "ok"


@pytest.mark.parametrize("total", [None, "bad", -3, 0])
def test_range_command_with_invalid_total_does_not_execute(total):
    match = match_chat_command("全本生成", total_chapters=total)
    assert match is None


def test_disabled_feature_does_not_route(monkeypatch):
    import core.config as config

    monkeypatch.setattr(config, "WRITING_CENTER_ENABLED", False)

    class Controller:
        def writing_commands(self):
            message = "disabled route must not acquire commands"
            raise AssertionError(message)

    assert route_chat_writing_command(Controller(), "停止任务", total_chapters=40) == (False, None)
