"""E10：Provider 层 usage 字段透传（token 用量，商业化核算成本用）。

统一契约：成功返回顶层 usage 键 = {"prompt_tokens", "completion_tokens", "total_tokens"}
或 None（源响应无计数）；失败返回不带 usage 键。门面 parse_result 必须原样透传。
全部 monkeypatch 打桩 requests，零真实网络。
"""


def _resp(payload, status=200):
    class R:
        status_code = status
        text = ""
        content = b""

        def json(self):
            return payload
    return R()


def test_ollama_usage_normalized(monkeypatch):
    from core.xiaoxi_engine.providers.ollama_provider import OllamaProvider

    def fake_post(url, json=None, timeout=None, **kw):
        return _resp({
            "message": {"role": "assistant", "content": "你好"},
            "prompt_eval_count": 120,
            "eval_count": 80,
            "done": True,
        })

    monkeypatch.setattr("requests.post", fake_post)
    out = OllamaProvider().chat(
        [{"role": "user", "content": "hi"}],
        model="m", temperature=0.7, max_tokens=100, timeout=5, options={}, extra={})
    assert out["success"]
    assert out["usage"] == {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200}


def test_ollama_usage_none_when_no_counts(monkeypatch):
    from core.xiaoxi_engine.providers.ollama_provider import OllamaProvider

    def fake_post(url, json=None, timeout=None, **kw):
        return _resp({"message": {"role": "assistant", "content": "你好"}, "done": True})

    monkeypatch.setattr("requests.post", fake_post)
    out = OllamaProvider().chat(
        [{"role": "user", "content": "hi"}],
        model="m", temperature=0.7, max_tokens=100, timeout=5, options={}, extra={})
    assert out["success"]
    assert out.get("usage") is None


def test_ollama_failure_has_no_usage(monkeypatch):
    from core.xiaoxi_engine.providers.ollama_provider import OllamaProvider

    def fake_post(url, json=None, timeout=None, **kw):
        return _resp({"error": "boom"}, status=500)

    monkeypatch.setattr("requests.post", fake_post)
    out = OllamaProvider().chat(
        [{"role": "user", "content": "hi"}],
        model="m", temperature=0.7, max_tokens=100, timeout=5, options={}, extra={})
    assert out["success"] is False
    assert "usage" not in out


def test_openai_usage_passthrough(monkeypatch):
    from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider
    from core import config as C
    monkeypatch.setattr(C, "OPENAI_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(C, "OPENAI_BASE_URL", "https://api.example.com/v1", raising=False)
    monkeypatch.setattr(C, "OPENAI_COMPATIBLE_MODEL", "gpt-x", raising=False)

    def fake_post(url, json=None, timeout=None, headers=None, **kw):
        return _resp({
            "choices": [{"message": {"role": "assistant", "content": "OK"}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80},
        })

    monkeypatch.setattr("requests.post", fake_post)
    out = OpenAICompatProvider().chat(
        [{"role": "user", "content": "hi"}],
        model=None, temperature=0.5, max_tokens=64, timeout=5, options={}, extra={})
    assert out["success"]
    assert out["usage"] == {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80}


def test_openai_usage_none_when_absent(monkeypatch):
    from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider
    from core import config as C
    monkeypatch.setattr(C, "OPENAI_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(C, "OPENAI_BASE_URL", "https://api.example.com/v1", raising=False)
    monkeypatch.setattr(C, "OPENAI_COMPATIBLE_MODEL", "gpt-x", raising=False)

    def fake_post(url, json=None, timeout=None, headers=None, **kw):
        return _resp({"choices": [{"message": {"role": "assistant", "content": "OK"}}]})

    monkeypatch.setattr("requests.post", fake_post)
    out = OpenAICompatProvider().chat(
        [{"role": "user", "content": "hi"}],
        model=None, temperature=0.5, max_tokens=64, timeout=5, options={}, extra={})
    assert out["success"]
    assert out.get("usage") is None


def test_parse_result_passthrough_usage():
    """门面工序4 不得丢顶层 usage（dict(result) 透传 + 缺失不伪造）。"""
    from core.xiaoxi_engine.pipeline.response_parser import parse_result
    usage = {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3}
    out = parse_result(
        {"success": True, "content": "x", "error": "", "raw": {}, "usage": usage},
        [{"stage": "transport", "status": "ok"}],
    )
    assert out["usage"] == usage
    out2 = parse_result(
        {"success": True, "content": "x", "error": "", "raw": {}},
        [{"stage": "transport", "status": "ok"}],
    )
    assert out2.get("usage") is None


def test_usage_total_tokens_self_heal(monkeypatch):
    """total_tokens 缺失时由两子项相加补齐（防上游只给两项）。"""
    from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider
    from core import config as C
    monkeypatch.setattr(C, "OPENAI_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(C, "OPENAI_BASE_URL", "https://api.example.com/v1", raising=False)
    monkeypatch.setattr(C, "OPENAI_COMPATIBLE_MODEL", "gpt-x", raising=False)

    def fake_post(url, json=None, timeout=None, headers=None, **kw):
        return _resp({
            "choices": [{"message": {"role": "assistant", "content": "OK"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 5},
        })

    monkeypatch.setattr("requests.post", fake_post)
    out = OpenAICompatProvider().chat(
        [{"role": "user", "content": "hi"}],
        model=None, temperature=0.5, max_tokens=64, timeout=5, options={}, extra={})
    assert out["usage"]["total_tokens"] == 12
