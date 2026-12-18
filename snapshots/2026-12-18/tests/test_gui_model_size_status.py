"""local_gguf 状态栏显示模型文件名与体积。"""

from __future__ import annotations

from core import gui


class _StatusLabel:
    def __init__(self):
        self.text = ""
        self.color = ""

    def config(self, *, text, fg):
        self.text = text
        self.color = fg


class _Root:
    def after(self, _delay, callback):
        callback()


def test_local_gguf_status_shows_file_size(tmp_path, monkeypatch):
    model = tmp_path / "qwen.gguf"
    model.write_bytes(b"x" * (2 * 1024**3))
    monkeypatch.setattr(gui.threading, "Thread", _SynchronousThread)
    monkeypatch.setattr("core.config.LLM_PROVIDER", "local_gguf", raising=False)
    monkeypatch.setattr("core.config.LOCAL_GGUF_MODEL_PATH", str(model), raising=False)

    window = gui.CompleteAssistantGUI.__new__(gui.CompleteAssistantGUI)
    window.root = _Root()
    window.status_lbl = _StatusLabel()

    window._check_ollama()

    assert "qwen.gguf" in window.status_lbl.text
    assert "2.0 GB" in window.status_lbl.text
    assert window.status_lbl.color == "green"


class _SynchronousThread:
    def __init__(self, target, daemon=None):
        self.target = target

    def start(self):
        self.target()
