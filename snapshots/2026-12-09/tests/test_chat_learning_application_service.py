"""Task14 聊天、设定讨论、自定义设定与主动学习应用服务契约。"""
from __future__ import annotations

import json
import threading
from types import SimpleNamespace
from typing import ClassVar

import pytest

from core.chat_application_service import ChatApplicationService, PendingCustomSettingStore
from core.learning_application_service import LearningApplicationService


class FakePersonality:
    def __init__(self):
        self.emotions = []

    def get_context(self):
        return "温和、严谨"

    def update_emotion(self, emotion):
        self.emotions.append(emotion)


class FakeTraining:
    def __init__(self):
        self.sessions = []
        self.reflections = 0

    def get_learning_context(self):
        return "无待办学习"

    def record_session(self, prompt, answer, emotion):
        self.sessions.append((prompt, answer, emotion))

    def reflect_and_learn(self, personality):
        self.reflections += 1


class MemoryPorts:
    """服务所需的窄端口；不构造真实 AIController。"""

    def __init__(self, tmp_path=None):
        self.tmp_path = tmp_path
        self.logs = []
        self.robot_name = "筱溪"
        self.robot_icon = "🌙"
        self.personality = FakePersonality()
        self.training = FakeTraining()
        self.permanent_memory = SimpleNamespace(get_context_string=lambda: "永久规则")
        self.knowledge_manager = SimpleNamespace(
            get_knowledge_for_context=lambda prompt: [
                {"title": "世界观", "summary": "双月时代", "source": "ledger"}
            ]
        )
        self.task_tracker = SimpleNamespace(get_task_context=lambda: "当前任务：无")
        self.plugin_capabilities = [
            {"action": "weather", "description": "查天气", "plugin": "tools"}
        ]
        self.conversation_lock = threading.RLock()
        self.conversation_history = [{"role": "user", "content": "上一轮"}]
        self.max_history_length = 10
        self.deadline = None
        self.test_project_dir = str(tmp_path) if tmp_path else None
        self.current_task_id = None
        self.current_task_status = "in_progress"
        self.pending_final_spec = None
        self.dialog_analyzer = SimpleNamespace(
            extract_spec=lambda **_kwargs: {"genre": "都市", "title": "夜行"}
        )
        self.saved_specs = []
        self.pending_settings = []
        self.save_history_calls = 0
        self.project_creations = 0
        self.raw_responses = []

    def log(self, message, level="INFO"):
        self.logs.append((level, message))

    def current_time(self):
        return "2026-12-06 03:10:00"

    def parse_json(self, raw):
        return json.loads(raw)

    @property
    def ask_deadline(self):
        return self.deadline

    def conversation_snapshot(self, limit=None):
        with self.conversation_lock:
            history = list(self.conversation_history)
        return history if limit is None else history[-limit:]

    def record_exchange(self, prompt, answer):
        self.raw_responses.append(answer)
        with self.conversation_lock:
            self.conversation_history.append({"role": "user", "content": prompt})
            self.conversation_history.append({"role": "assistant", "content": answer})

    def save_history(self):
        self.save_history_calls += 1

    def save_discussion_spec(self, spec, prompt):
        self.saved_specs.append((spec, prompt))

    def store_pending_custom_settings(self, settings):
        self.pending_settings.append(settings)

    def resolve_project_dir(self):
        return self.test_project_dir

    def redirect_project_creation(self, prompt):
        self.project_creations += 1
        return {"action": "project_creation", "explanation": "redirected"}


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, messages, timeout=None, options=None):
        self.calls.append({"messages": messages, "timeout": timeout, "options": options})
        if len(self.responses) == 1:
            return self.responses[0]
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def _disable_unrelated_llm_side_paths(monkeypatch):
    from core import config
    from core.chat_application_service import ChatApplicationService

    monkeypatch.setattr(config, "LLM_EMOTION_DETECTION_ENABLED", False, raising=False)
    from core.message_element_extractor import MessageElementExtractor
    monkeypatch.setattr(MessageElementExtractor, "_llm_extract_elements", lambda *_args, **_kwargs: [])
    # 主聊天 LLM 由各用例的 FakeLLM 精确断言；元素提取是独立外连旁路，本模块不验证它。
    monkeypatch.setattr(ChatApplicationService, "_dynamic_context", lambda self, prompt: "")


def _assert_normal_chat_call(llm, ports):
    """普通聊天的公共副作用断言；拆分以降低单测复杂度。"""
    call = llm.calls[0]
    assert ports.save_history_calls == 1
    assert ports.training.sessions == [("你好", "普通回复", "neutral")]
    assert ports.training.reflections == 1
    return call


def test_chat_preserves_context_plugin_message_and_normal_output_params(monkeypatch, tmp_path):
    from core import config
    monkeypatch.setattr(config, "CHAT_MAX_OUTPUT_TOKENS", 1234, raising=False)
    monkeypatch.setattr(config, "CHAT_TIMEOUT", 44, raising=False)
    ports = MemoryPorts(tmp_path)
    llm = FakeLLM([{"success": True, "content": "普通回复"}])
    service = ChatApplicationService(ports, llm=llm, sleeper=lambda _: None)

    result = service.chat("你好", plugin_result={"ok": True}, intent={"primary_intent": "chat"})

    assert result == {"action": "chat", "explanation": "普通回复", "need_confirm": False}
    call = _assert_normal_chat_call(llm, ports)
    assert call["options"] == {"num_predict": 1234}
    assert call["timeout"] == 44
    system = call["messages"][0]["content"]
    for expected in ("永久规则", "双月时代", "温和、严谨", "当前任务：无", "weather", "用户情绪：neutral"):
        assert expected in system
    assert call["messages"][1] == {"role": "user", "content": "上一轮"}
    assert "[系统执行结果]" in call["messages"][-1]["content"]
    assert '"ok": true' in call["messages"][-1]["content"]


def test_learning_mode_uses_legacy_large_output_and_plain_user_prompt(monkeypatch):
    from core import config
    monkeypatch.setattr(config, "MAX_OUTPUT_TOKENS", 16000, raising=False)
    monkeypatch.setattr(config, "REQUEST_TIMEOUT", 120, raising=False)
    ports = MemoryPorts()
    llm = FakeLLM([{"success": True, "content": "学习模式回复"}])
    service = ChatApplicationService(ports, llm=llm)

    service.chat("学习", is_learning_mode=True)

    call = llm.calls[0]
    assert call["options"] == {"num_predict": 16000}
    assert call["timeout"] == 120
    assert call["messages"][-1] == {"role": "user", "content": "学习"}


def test_cooldown_wait_is_bounded_and_does_not_consume_failure_attempt(monkeypatch):
    from core import config
    monkeypatch.setattr(config, "LLM_COOLDOWN_SECONDS", 0, raising=False)
    ports = MemoryPorts()
    ports.deadline = None
    sleeps = []
    responses = [
        {"success": False, "error": "cooldown_throttled", "cooldown_remaining": 0},
        {"success": True, "content": "冷却后回复"},
    ]
    llm = FakeLLM(responses)
    service = ChatApplicationService(ports, llm=llm, sleeper=sleeps.append)

    result = service.chat("在吗")

    assert result["explanation"] == "冷却后回复"
    assert len(llm.calls) == 2
    assert sleeps == [1.0]


def test_setting_discussion_saves_only_last_spec_and_never_enters_pending_confirmation():
    ports = MemoryPorts()
    ports.dialog_analyzer = SimpleNamespace(
        extract_spec=lambda **_kwargs: {"genre": "都市", "title": "夜行"}
    )
    llm = FakeLLM([{"success": True, "content": "这个题材很有潜力，主角的金手指是什么？"}])
    service = ChatApplicationService(ports, llm=llm)

    result = service.discuss_setting("聊聊都市夜行")

    assert result["action"] == "chat"
    assert "金手指" in result["explanation"]
    assert ports.saved_specs == [({"genre": "都市", "title": "夜行"}, "聊聊都市夜行")]
    assert ports.pending_final_spec is None
    assert "书名《夜行》" in llm.calls[0]["messages"][1]["content"]


def test_custom_settings_merge_atomically_and_register_ledger_once(tmp_path):
    ports = MemoryPorts(tmp_path)
    service = ChatApplicationService(ports, llm=FakeLLM([]))

    first = service.custom_setting("主角：林默", intent={})
    second = service.custom_setting("主角：林默\n世界观：双月", intent={})

    assert first["need_confirm"] is False
    assert "已保存" in second["explanation"]
    path = tmp_path / "03_设定" / "custom_settings.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "主角": "林默", "世界观": "双月"
    }
    from core.setting_ledger_manager import SettingLedgerManager
    ledger = SettingLedgerManager(str(tmp_path))
    entries = [
        item for item in ledger.get_all_settings()
        if str(item.get("card_file", "")).endswith("custom_settings.json")
    ]
    assert {item["name"] for item in entries} == {"主角", "世界观"}
    assert len(entries) == 2


def test_custom_setting_without_project_uses_explicit_pending_port():
    ports = MemoryPorts(tmp_path=None)
    service = ChatApplicationService(ports, llm=FakeLLM([]))

    result = service.custom_setting("金手指：时间回溯")

    assert "还没有正式创建项目" in result["explanation"]
    assert ports.pending_settings == [{"金手指": "时间回溯"}]


def test_pending_custom_store_survives_restart_and_drains_after_project_creation(tmp_path):
    pending_path = tmp_path / "global" / "pending.json"
    store = PendingCustomSettingStore(pending_path)
    store.save({"主角": "林默"})
    reloaded = PendingCustomSettingStore(pending_path)

    assert reloaded.drain(tmp_path / "project") == 1
    assert json.loads((tmp_path / "project" / "03_设定" / "custom_settings.json").read_text(encoding="utf-8")) == {
        "主角": "林默"
    }
    assert json.loads(pending_path.read_text(encoding="utf-8")) == {}


def test_pending_custom_store_keeps_topics_isolated(tmp_path):
    pending_path = tmp_path / "global" / "pending.json"
    store = PendingCustomSettingStore(pending_path)
    store.save({"主角": "林默"}, scope="book-a")
    store.save({"主角": "苏晴"}, scope="book-b")

    with pytest.raises(ValueError, match="多个话题"):
        PendingCustomSettingStore(pending_path).drain(tmp_path / "wrong")
    assert store.drain(tmp_path / "project-a", scope="book-a") == 1
    assert store.drain(tmp_path / "project-b", scope="book-b") == 1


def test_discussion_spec_persistence_failure_does_not_block_reply():
    class FailingPorts(MemoryPorts):
        def save_discussion_spec(self, spec, prompt):
            message = "state unavailable"
            raise OSError(message)

    ports = FailingPorts()
    llm = FakeLLM([{"success": True, "content": "我们先聊聊主角的目标和核心冲突吧？"}])
    service = ChatApplicationService(ports, llm=llm)

    result = service.discuss_setting("聊聊都市夜行")
    assert result["action"] == "chat"
    assert "主角" in result["explanation"]
    assert any("spec 保存失败" in message for _, message in ports.logs)


def test_pending_final_spec_still_redirects_to_project_creation():
    ports = MemoryPorts()
    ports.pending_final_spec = {"title": "已有方案"}
    service = ChatApplicationService(ports, llm=FakeLLM([]))

    result = service.custom_setting("主角改成林默")

    assert result["action"] == "project_creation"
    assert ports.project_creations == 1


def test_active_learning_uses_engine_pipeline_and_preserves_response():
    class Engine:
        def __init__(self):
            self.calls = []

        def identify_knowledge_gap(self, prompt, context):
            self.calls.append(("gap", prompt, context))
            return {"topic": prompt}

        def find_learning_resources(self, gap):
            self.calls.append(("resources", gap))
            return [{"title": "教程"}]

        def select_learning_method(self, gap, resources):
            self.calls.append(("method", gap, resources))
            return {"id": "practice"}

        def execute_learning(self, gap, method, resources):
            self.calls.append(("execute", gap, method, resources))
            return {"success": True, "message": "已学会"}

    engine = Engine()
    logs = []
    service = LearningApplicationService(engine, log=lambda msg, level="INFO": logs.append(msg))
    result = service.learn("学习时间管理")

    assert result == {
        "action": "chat", "explanation": "✅ 学习完成：已学会", "need_confirm": False
    }
    assert [call[0] for call in engine.calls] == ["gap", "resources", "method", "execute"]
    assert engine.calls[0][2] == {"success": False, "message": "用户要求学习"}


def test_learning_without_engine_returns_explicit_unavailable():
    service = LearningApplicationService(None)
    assert service.learn("学习")["explanation"] == "❌ 学习引擎未初始化"


def test_chat_ports_parse_json_fallback_uses_canonical_extractor():
    from core.chat_application_service import ControllerChatPorts

    ports = ControllerChatPorts(object())
    assert ports.parse_json('说明\n```json\n{"genre": "都市"}\n```') == {"genre": "都市"}


def test_learning_suggestions_have_single_offline_source_and_legacy_entry(capsys):
    from core.ai_controller_helpers import print_learning_suggestions as legacy
    from core.learning_application_service import learning_suggestion_lines

    lines = learning_suggestion_lines()
    assert any("推荐学习方向" in line for line in lines)
    assert any("常用公开知识站点" in line for line in lines)
    assert any("本地 GGUF" in line for line in lines)
    legacy()
    output = capsys.readouterr().out
    assert "推荐学习方向" in output
    assert "Python 官方文档" in output


def test_task_executor_learning_request_uses_same_application_service():
    from core.task_executor import TaskExecutor

    class Engine:
        def identify_knowledge_gap(self, prompt, context):
            assert context["message"] == "用户要求学习"
            return {"topic": prompt}

        def find_learning_resources(self, gap):
            return []

        def select_learning_method(self, gap, resources):
            return {"id": "read"}

        def execute_learning(self, gap, method, resources):
            return {"success": True, "message": "执行器学习完成"}

    executor = TaskExecutor()
    executor.learning_engine = Engine()
    result = executor._handle_learning_request("学习契约测试")
    assert result["explanation"] == "✅ 学习完成：执行器学习完成"


def test_learning_engines_have_no_controller_private_access():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "core"
    for filename in ("self_learning_engine.py", "self_evolution_engine.py"):
        tree = ast.parse((root / filename).read_text(encoding="utf-8"))
        violations = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute) or not node.attr.startswith("_"):
                continue
            value = node.value
            if isinstance(value, ast.Name) and value.id in {"controller", "ai_controller"}:
                violations.append((node.lineno, ast.unparse(node)))
            if isinstance(value, ast.Attribute) and value.attr in {
                "controller", "ai_controller", "main_controller",
            }:
                violations.append((node.lineno, ast.unparse(node)))
        assert violations == [], filename


def test_controller_chat_methods_are_thin_delegates(monkeypatch):
    from core import ai_controller_chat_actions_mixin as module
    from core.ai_controller_chat_actions_mixin import AIChatSettingMixin

    calls = []

    class Stub:
        def chat(self, *args, **kwargs):
            calls.append(("chat", args, kwargs))
            return {"action": "chat"}

        def discuss_setting(self, prompt):
            calls.append(("discuss", prompt))
            return {"action": "chat", "explanation": "discuss"}

        def custom_setting(self, prompt, intent=None):
            calls.append(("custom", prompt, intent))
            return {"action": "chat", "explanation": "custom"}

    monkeypatch.setattr(module, "chat_service_for", lambda owner: Stub())
    mixin = AIChatSettingMixin()
    assert mixin._handle_chat("hi", plugin_result={"x": 1}, is_learning_mode=True, intent={}) == {"action": "chat"}
    assert mixin._handle_setting_discussion("聊设定")["explanation"] == "discuss"
    assert mixin._handle_custom_setting("改设定", {"primary_intent": "custom_setting"})["explanation"] == "custom"
    assert calls[0] == ("chat", ("hi",), {
        "plugin_result": {"x": 1}, "is_learning_mode": True, "intent": {}
    })


def test_start_learning_is_registered_and_routed_before_generic_chat():
    from core.ai_controller_event_governance_mixin import AIEventGovernanceMixin
    from core.ai_controller_routing_helpers import _ask_ai_lightweight_actions

    class RegistryHost(AIEventGovernanceMixin):
        _action_registry: ClassVar[dict] = {}
        _handle_not_implemented = None
        _handle_start_learning = staticmethod(lambda prompt, intent=None: {
            "action": "chat", "explanation": f"learn:{prompt}"
        })

        def _log(self, *args, **kwargs):
            pass

    host = RegistryHost()
    AIEventGovernanceMixin._register_default_actions(host)
    handler, requires_params = host._action_registry["start_learning"]
    assert handler("学习时间管理")["explanation"] == "learn:学习时间管理"
    assert requires_params is True

    class RouteHost:
        _conversation_lock = threading.RLock()

        def _detect_actions(self, prompt):
            return ["start_learning"]

        def _handle_start_learning(self, prompt):
            return {"action": "chat", "explanation": "active-learning"}

        def _log(self, *args, **kwargs):
            pass

        def _save_conversation_history(self):
            pass

    hit, result = _ask_ai_lightweight_actions(RouteHost(), "学习时间管理")
    assert hit is True
    assert result["explanation"] == "active-learning"
