"""P320: local inference server must not treat an exited child as ready."""

from __future__ import annotations

from core.xiaoxi_engine.pipeline.local_llm_server import LocalLLMServer


class _Process:
    def __init__(self, exit_code):
        self.exit_code = exit_code
        self.terminated = False

    def poll(self):
        return self.exit_code

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=5):
        return self.exit_code


def _ready_server(exit_code):
    server = LocalLLMServer()
    server._process = _Process(exit_code)
    server._port = 8123
    server._ready = True
    server._backend = "python-endpoint"
    return server


def test_is_running_false_when_child_exited():
    server = _ready_server(1)

    assert server.is_running is False


def test_start_does_not_return_stale_url_after_child_exit(monkeypatch):
    server = _ready_server(7)
    launches = []

    def _launch(*_args):
        launches.append("launched")
        server._process = _Process(None)

    monkeypatch.setattr(server, "stop", lambda: None)
    monkeypatch.setattr(server, "_launch_backend", _launch)
    monkeypatch.setattr(server, "_port_ready", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "core.xiaoxi_engine.pipeline.local_llm_server.LocalLLMServer._find_free_port",
        lambda *_args: 8124,
    )

    url = server.start(model_path="model.gguf")

    assert launches == ["launched"]
    assert url == "http://127.0.0.1:8123/v1" or url == "http://127.0.0.1:8124/v1"


def test_start_reuses_live_child_url():
    server = _ready_server(None)

    assert server.start() == "http://127.0.0.1:8123/v1"


def test_invalid_start_timeout_falls_back_to_180(monkeypatch):
    from core import config

    server = _ready_server(None)
    monkeypatch.setattr(config, "LOCAL_OPENAI_START_TIMEOUT", "bad", raising=False)

    assert server._start_timeout() == 180.0


def test_invalid_endpoint_numeric_config_uses_safe_defaults(monkeypatch, tmp_path):
    from core import config

    server = LocalLLMServer()
    for name, value in {
        "LOCAL_OPENAI_N_CTX": "bad",
        "LOCAL_OPENAI_THREADS": None,
        "LOCAL_OPENAI_GPU_LAYERS": {"bad": 1},
        "LOCAL_OPENAI_MAX_TOKENS_CAP": [],
    }.items():
        monkeypatch.setattr(config, name, value, raising=False)

    args = server._build_endpoint_args(
        "python.exe", tmp_path / "server.py", "model.gguf", 8192, -1,
    )

    assert args[args.index("--n-ctx") + 1] == "8192"
    assert args[args.index("--threads") + 1] == "4"
    assert args[args.index("--gpu-layers") + 1] == "0"
    assert args[args.index("--max-tokens-cap") + 1] == "4096"
