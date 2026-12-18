"""本地 GGUF 必须执行 wall-clock 超时，不能忽略 timeout 或把截断稿当成功。"""
from __future__ import annotations

from types import SimpleNamespace

from core.xiaoxi_engine.providers.local_gguf_provider import (
    LocalGGUFProvider,
    deadline_stop,
)


def test_deadline_stop_returns_true_after_deadline():
    clock = [10.0]
    stop = deadline_stop(timeout=2.0, monotonic=lambda: clock[0])
    assert stop([], []) is False
    clock[0] = 12.1
    assert stop([], []) is True


def test_parse_output_preserves_content_when_usage_is_malformed():
    content, usage = LocalGGUFProvider._parse_chat_output({
        "choices": [{"message": {"content": "完整正文"}}],
        "usage": {"prompt_tokens": "bad", "completion_tokens": [], "total_tokens": object()},
    })
    assert content == "完整正文"
    assert usage == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_parse_output_ignores_malformed_choice_but_not_usage():
    content, usage = LocalGGUFProvider._parse_chat_output({
        "choices": [None],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2},
    })
    assert content == ""
    assert usage == {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}


def test_chat_wraps_create_completion_and_reports_timeout(monkeypatch):
    provider = object.__new__(LocalGGUFProvider)
    calls = []

    def create_completion(**kwargs):
        calls.append(kwargs)
        criteria = kwargs["stopping_criteria"]
        assert callable(criteria)
        assert criteria([], []) is False
        return {
            "choices": [{"text": "部分正文", "finish_reason": "length"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
        }

    def chat_completion(**kwargs):
        Clock.value = 102.0  # chat 模板/模型准备已耗时 2 秒，超时应从此后真正 decode 起算。
        output = llm.create_completion(prompt="rendered chat", max_tokens=kwargs["max_tokens"])
        return {
            "choices": [{
                "message": {"content": "部分正文"},
                "finish_reason": output["choices"][0]["finish_reason"],
            }],
            "usage": output["usage"],
        }

    llm = SimpleNamespace(
        create_chat_completion=chat_completion,
        create_completion=create_completion,
    )
    monkeypatch.setattr(LocalGGUFProvider, "_ensure_model", classmethod(lambda cls: llm))
    monkeypatch.setattr(LocalGGUFProvider, "_apply_context_budget", staticmethod(lambda *args: None))
    monkeypatch.setattr(LocalGGUFProvider, "_apply_sampling_options", staticmethod(lambda *args: None))

    class Clock:
        value = 100.0

        @classmethod
        def now(cls):
            return cls.value

    monkeypatch.setattr("core.xiaoxi_engine.providers.local_gguf_provider.time.monotonic", Clock.now)
    result = provider.chat(
        [{"role": "user", "content": "写一章"}], model="qwen", temperature=0.7,
        max_tokens=100, timeout=1, options={}, extra={},
    )
    assert calls and "stopping_criteria" in calls[0]
    assert result["success"] is False
    assert result.get("truncated") is True
    assert result["content"] == "部分正文"
    assert "截断" in result["error"]


def test_timeout_starts_after_inference_lock_queue_wait(monkeypatch):
    import threading
    import time

    provider = object.__new__(LocalGGUFProvider)
    provider._inference_lock = threading.Lock()
    clock = [100.0]
    observed = {}

    def create_completion(**kwargs):
        observed["timed_out_before_decode"] = kwargs["stopping_criteria"]([], [])
        return {"choices": [{"text": "正文", "finish_reason": "stop"}]}

    def chat_completion(**kwargs):
        output = llm.create_completion(prompt="rendered", max_tokens=kwargs["max_tokens"])
        return {
            "choices": [{
                "message": {"content": "完整正文"},
                "finish_reason": output["choices"][0]["finish_reason"],
            }], "usage": {},
        }

    llm = SimpleNamespace(create_chat_completion=chat_completion, create_completion=create_completion)
    monkeypatch.setattr(LocalGGUFProvider, "_ensure_model", classmethod(lambda cls: llm))
    monkeypatch.setattr(LocalGGUFProvider, "_apply_context_budget", staticmethod(lambda *args: None))
    monkeypatch.setattr(LocalGGUFProvider, "_apply_sampling_options", staticmethod(lambda *args: None))
    monkeypatch.setattr("core.xiaoxi_engine.providers.local_gguf_provider.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("core.config.LLM_COOLDOWN_SECONDS", 0, raising=False)

    results = []
    provider._inference_lock.acquire()
    worker = threading.Thread(target=lambda: results.append(provider.chat(
        [{"role": "user", "content": "检查"}], model="qwen", temperature=0.2,
        max_tokens=10, timeout=1, options={}, extra={},
    )))
    worker.start()
    time.sleep(0.05)
    clock[0] = 109.0  # 排队 9 秒；旧实现会在获得锁前就已超时。
    provider._inference_lock.release()
    worker.join(timeout=5)
    assert not worker.is_alive()
    assert observed["timed_out_before_decode"] is False
    assert results[0]["success"] is True
    assert results[0]["queue_wait_seconds"] >= 9
