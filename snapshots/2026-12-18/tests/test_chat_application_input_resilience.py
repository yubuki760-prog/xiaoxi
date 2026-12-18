"""P351：ChatApplicationService 对坏模型结果、坏上下文和坏暂存数据的韧性。"""

import json

from core.chat_application_service import ChatApplicationService, PendingCustomSettingStore


class _Memory:
    def get_context_string(self):
        return ""


class _Personality:
    def get_context(self):
        return ""

    def update_emotion(self, emotion):
        self.emotion = emotion


class _Training:
    def get_learning_context(self):
        return ""

    def record_session(self, *args):
        return None


class _Tasks:
    def get_task_context(self):
        return ""


class _Knowledge:
    def get_knowledge_for_context(self, prompt):
        return [None, {"content": "有效知识"}, 7]


class _Ports:
    def __init__(self):
        self.robot_name = "筱溪"
        self.robot_icon = ""
        self.permanent_memory = _Memory()
        self.personality = _Personality()
        self.training = _Training()
        self.task_tracker = _Tasks()
        self.knowledge_manager = _Knowledge()
        self.plugin_capabilities = [None, {"action": "time"}]
        self.max_history_length = 10
        self.records = []
        self.saved = 0
        self.ask_deadline = None

    def current_time(self):
        return "now"

    def log(self, *args, **kwargs):
        return None

    def conversation_snapshot(self, *args, **kwargs):
        return [None, {"role": "user", "content": "hi"}]

    def parse_json(self, raw):
        return {}

    def record_exchange(self, prompt, answer):
        self.records.append((prompt, answer))

    def save_history(self):
        self.saved += 1


def _service(monkeypatch, llm, stub_dynamic=True):
    ports = _Ports()
    service = ChatApplicationService(ports, llm=llm, sleeper=lambda _: None)
    monkeypatch.setattr(service, "detect_emotion", lambda text: "neutral")
    if stub_dynamic:
        monkeypatch.setattr(service, "_dynamic_context", lambda prompt: "")
    monkeypatch.setattr(service, "_offline_fallback", lambda prompt: None)
    return service


def test_chat_none_result_degrades_without_crashing(monkeypatch):
    service = _service(monkeypatch, lambda *a, **k: None)
    result = service.chat("你好")
    assert result["action"] == "chat"
    assert "未知错误" in result["explanation"] or result["explanation"]
    assert len(service.ports.records) == 1


def test_chat_success_none_content_is_not_recorded_as_success(monkeypatch):
    calls = []

    def llm(messages, **kwargs):
        calls.append(messages)
        return {"success": True, "content": None}

    service = _service(monkeypatch, llm)
    result = service.chat("你好")
    assert result["action"] == "chat"
    assert result.get("is_offline_fallback") is not True
    assert len(calls) == 3
    assert service.ports.records[0][1] != "None"


def test_dynamic_context_skips_non_mapping_active_rows(monkeypatch):
    service = _service(monkeypatch, lambda *a, **k: {"success": True, "content": "ok"}, stub_dynamic=False)
    extractor = type("Extractor", (), {})()
    extractor.extract_from_history = lambda **kwargs: {"active_settings": [None, {"confidence": 0.9, "content": "设定"}]}
    service._element_extractor = extractor
    context = service._dynamic_context("提示")
    assert "设定" in context


def test_continue_truncated_non_mapping_result_and_response(monkeypatch):
    service = _service(monkeypatch, lambda *a, **k: None)
    long_answer = "这是一段没有结束的话" * 15
    assert service._continue_truncated(None, None, [], 10, 100) == ""
    result = {"truncated": True}
    assert service._continue_truncated(result, long_answer, [], 10, 100) == long_answer


def test_detect_emotion_none_prompt_falls_back_neutral(monkeypatch):
    service = _service(monkeypatch, lambda *a, **k: {"success": False}, stub_dynamic=False)
    monkeypatch.setattr("core.config.LLM_EMOTION_DETECTION_ENABLED", False, raising=False)
    assert service.detect_emotion(None) == "neutral"


def test_pending_store_flat_legacy_payload_migrates(tmp_path):
    path = tmp_path / "pending.json"
    path.write_text(json.dumps({"题材": "都市"}), encoding="utf-8")
    store = PendingCustomSettingStore(path)
    assert store._read_scopes() == {"default": {"题材": "都市"}}

    path.write_text(json.dumps({"scopes": {"a": None, "b": {"x": "y"}}}), encoding="utf-8")
    assert store._read_scopes() == {"b": {"x": "y"}}
