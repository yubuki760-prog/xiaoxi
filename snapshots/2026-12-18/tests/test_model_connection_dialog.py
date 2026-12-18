"""模型连接弹窗（API / 本地模型）持久化契约测试。

背景（2026-10-15）：exe 连不上模型的根因 = frozen 模式 BASE_DIR 为 exe 所在目录，
core/config.py 只读 BASE_DIR/.env，exe 旁无 .env → 全默认 LLM_PROVIDER="ollama"
（禁用路线）+ LOCAL_GGUF_MODEL_PATH 空。修复 = 启动连接弹窗把选择写进 BASE_DIR/.env。

本测试钉死纯逻辑契约（弹窗 UI 不在测试范围）：
  1. build_env_updates：API / 本地两种模式产出与 core/config 校验规则一致的键集；
  2. read_env / upsert_env / verify_env：行级 upsert 保留注释，写后可回读校验；
  3. save_connection：落盘 .env 并可被 current_connection 正确读回；
  4. scan_local_models / should_auto_show 辅助行为。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from core.model_connection_dialog import (
    ConnectionConfigError,
    apply_env_hot_reload,
    auto_search_models,
    build_env_updates,
    current_connection,
    default_model_roots,
    is_gguf_file,
    looks_like_model_file,
    probe_api_connection,
    read_env,
    save_connection,
    scan_local_models,
    should_auto_show,
    upsert_env,
    verify_env,
)


# ---------------------------------------------------------------- 1. 构造 .env 更新集
class TestBuildEnvUpdates:
    def test_api_mode_produces_openai_compat_keys(self):
        updates = build_env_updates(
            "api",
            api_base_url="https://api.deepseek.com/v1",
            api_key="sk-test-123",
            model_name="deepseek-chat",
        )
        assert updates["LLM_PROVIDER"] == "openai_compat"
        assert updates["OPENAI_BASE_URL"] == "https://api.deepseek.com/v1"
        assert updates["OPENAI_API_KEY"] == "sk-test-123"
        # openai_compat_provider 消费 OPENAI_COMPATIBLE_MODEL；MODEL_NAME 同步保持全链路一致
        assert updates["OPENAI_COMPATIBLE_MODEL"] == "deepseek-chat"
        assert updates["MODEL_NAME"] == "deepseek-chat"

    def test_local_mode_produces_local_gguf_keys(self):
        updates = build_env_updates("local", local_model_path=r"D:\models\qwen.gguf")
        assert updates["LLM_PROVIDER"] == "local_gguf"
        assert updates["LOCAL_GGUF_MODEL_PATH"] == r"D:\models\qwen.gguf"
        # 本地模式不得反向覆盖云端键
        assert "OPENAI_API_KEY" not in updates
        assert "OPENAI_BASE_URL" not in updates

    def test_mode_alias_normalized(self):
        assert build_env_updates("openai_compat", api_base_url="http://127.0.0.1:8000/v1",
                                 api_key="k", model_name="m")["LLM_PROVIDER"] == "openai_compat"
        assert build_env_updates("local_gguf", local_model_path="a.gguf")["LLM_PROVIDER"] == "local_gguf"

    def test_invalid_mode_raises(self):
        with pytest.raises(ConnectionConfigError):
            build_env_updates("ollama", local_model_path="a.gguf")

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"api_base_url": "", "api_key": "k", "model_name": "m"},
            {"api_base_url": "ftp://bad", "api_key": "k", "model_name": "m"},
            {"api_base_url": "http://ok", "api_key": "", "model_name": "m"},
            {"api_base_url": "http://ok", "api_key": "k", "model_name": ""},
        ],
    )
    def test_api_mode_missing_fields_raises(self, kwargs):
        with pytest.raises(ConnectionConfigError):
            build_env_updates("api", **kwargs)

    def test_local_mode_empty_path_raises(self):
        with pytest.raises(ConnectionConfigError):
            build_env_updates("local", local_model_path="   ")


# ---------------------------------------------------------------- 2. .env 行级读写
class TestEnvReadWrite:
    def test_read_env_missing_file_returns_empty(self, tmp_path: Path):
        assert read_env(tmp_path) == {}

    def test_upsert_env_preserves_comments_and_order(self, tmp_path: Path):
        env = tmp_path / ".env"
        env.write_text("# 头部注释\nMODEL_NAME=old\nKEEP_ME=1\n", encoding="utf-8")
        upsert_env(tmp_path, {"MODEL_NAME": "new", "ADDED": "2"})
        text = env.read_text(encoding="utf-8")
        assert "# 头部注释" in text
        assert "MODEL_NAME=new" in text
        assert "MODEL_NAME=old" not in text
        assert "KEEP_ME=1" in text
        assert "ADDED=2" in text
        assert read_env(tmp_path) == {"MODEL_NAME": "new", "KEEP_ME": "1", "ADDED": "2"}

    def test_upsert_env_none_value_deletes_key(self, tmp_path: Path):
        env = tmp_path / ".env"
        env.write_text("A=1\nB=2\n", encoding="utf-8")
        upsert_env(tmp_path, {"A": None})
        assert read_env(tmp_path) == {"B": "2"}

    def test_verify_env_reports_bad_keys(self, tmp_path: Path):
        upsert_env(tmp_path, {"X": "1", "Y": "2"})
        ok, bad = verify_env(tmp_path, {"X": "1", "Y": "2"})
        assert ok
        assert bad == []
        ok, bad = verify_env(tmp_path, {"X": "1", "Y": "9", "Z": "0"})
        assert not ok
        assert sorted(bad) == ["Y", "Z"]


# ---------------------------------------------------------------- 3. save_connection 回读闭环
class TestSaveConnection:
    def test_save_api_then_read_back(self, tmp_path: Path):
        saved = save_connection(
            tmp_path, "api",
            api_base_url="https://api.moonshot.cn/v1",
            api_key="sk-moon",
            model_name="moonshot-v1-8k",
        )
        ok, bad = verify_env(tmp_path, saved)
        assert ok
        assert bad == []
        cur = current_connection(tmp_path)
        assert cur["mode"] == "api"
        assert cur["api_base_url"] == "https://api.moonshot.cn/v1"
        assert cur["api_key"] == "sk-moon"
        assert cur["model_name"] == "moonshot-v1-8k"

    def test_save_local_then_read_back(self, tmp_path: Path):
        model = tmp_path / "models" / "qwen3.5.gguf"
        model.parent.mkdir(parents=True)
        model.write_bytes(b"gguf")
        save_connection(tmp_path, "local", local_model_path=str(model))
        cur = current_connection(tmp_path)
        assert cur["mode"] == "local"
        assert cur["local_model_path"] == str(model)

    def test_save_local_switch_from_api_clears_provider(self, tmp_path: Path):
        save_connection(tmp_path, "api",
                        api_base_url="http://127.0.0.1:8000/v1", api_key="k", model_name="m")
        save_connection(tmp_path, "local", local_model_path="D:/m.gguf")
        env = read_env(tmp_path)
        assert env["LLM_PROVIDER"] == "local_gguf"
        # 切换后 core/config 的 openai 校验不再生效，但键值可保留（不再被消费）
        assert env["LOCAL_GGUF_MODEL_PATH"] == "D:/m.gguf"


# ---------------------------------------------------------------- 4. 辅助行为
class TestHelpers:
    def test_scan_local_models_finds_gguf(self, tmp_path: Path):
        (tmp_path / "models").mkdir()
        (tmp_path / "models" / "a.gguf").write_bytes(b"x")
        (tmp_path / "b.GGUF").write_bytes(b"x")
        (tmp_path / "c.txt").write_bytes(b"x")
        found = scan_local_models(tmp_path)
        names = {Path(p).name.lower() for p in found}
        assert names == {"a.gguf", "b.gguf"}

    def test_should_auto_show_false_outside_frozen(self, monkeypatch):
        monkeypatch.delenv("XIAOXI_PACKAGED", raising=False)
        monkeypatch.setattr(sys, "frozen", None, raising=False)
        assert should_auto_show() is False

    def test_should_auto_show_true_when_packaged(self, monkeypatch):
        monkeypatch.setenv("XIAOXI_PACKAGED", "1")
        assert should_auto_show() is True


# ---------------------------------------------------------------- 5. 模型发现（GGUF magic + 广域搜索）
class TestModelDiscovery:
    def test_is_gguf_file_magic_header(self, tmp_path: Path):
        good = tmp_path / "blob1"
        good.write_bytes(b"GGUF" + b"\x03\x00\x00\x00" + b"rest")
        bad = tmp_path / "blob2"
        bad.write_bytes(b"xxxxdata")
        tiny = tmp_path / "blob3"
        tiny.write_bytes(b"GG")
        assert is_gguf_file(good) is True
        assert is_gguf_file(bad) is False
        assert is_gguf_file(tiny) is False
        assert is_gguf_file(tmp_path / "missing") is False

    def test_looks_like_model_file_trusts_gguf_suffix(self, tmp_path: Path):
        # 旧契约：.gguf 后缀直接信任（历史测试用 b"x" 内容）
        f = tmp_path / "a.gguf"
        f.write_bytes(b"x")
        assert looks_like_model_file(f) is True
        # 无后缀 Ollama blob：必须靠 GGUF magic 识别
        blob = tmp_path / "sha256-abc123"
        blob.write_bytes(b"GGUF\x02\x00\x00\x00")
        assert looks_like_model_file(blob) is True
        # 无后缀非 GGUF：排除
        junk = tmp_path / "sha256-deadbeef"
        junk.write_bytes(b"MZ\x90\x00junk")
        assert looks_like_model_file(junk) is False

    def test_scan_local_models_finds_extensionless_blob(self, tmp_path: Path):
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        (blobs / "sha256-testmodel").write_bytes(b"GGUF\x03\x00\x00\x00")
        (blobs / "sha256-deadbeef").write_bytes(b"not-a-model")
        (blobs / "notes.bin").write_bytes(b"GGUF")  # magic 命中即认（宽容策略，不按扩展名武断排除）
        found = scan_local_models(tmp_path)
        names = {Path(p).name for p in found}
        assert "sha256-testmodel" in names
        assert "sha256-deadbeef" not in names

    def test_auto_search_models_explicit_roots(self, tmp_path: Path):
        root_a = tmp_path / "llm_models" / "blobs"
        root_a.mkdir(parents=True)
        (root_a / "m1.gguf").write_bytes(b"x")
        root_b = tmp_path / "other"
        root_b.mkdir()
        (root_b / "m2.gguf").write_bytes(b"x")
        # 目录名命中模型目录词 → 直接深扫；普通目录也可被扫
        found = auto_search_models([str(root_a), str(root_b), str(root_b)], max_depth=4)
        names = {Path(p).name for p in found}
        assert names == {"m1.gguf", "m2.gguf"}
        # 去重：同一 root 给两次只出一份
        assert len(found) == len(set(found))

    def test_auto_search_models_nested_model_dir(self, tmp_path: Path):
        nested = tmp_path / "D" / "llm_models" / "blobs"
        nested.mkdir(parents=True)
        (nested / "qwen.gguf").write_bytes(b"x")
        found = auto_search_models([str(tmp_path / "D")], max_depth=4)
        assert any(Path(p).name == "qwen.gguf" for p in found)

    def test_default_model_roots_includes_env_var(self, monkeypatch, tmp_path: Path):
        monkeypatch.setenv("XIAOXI_MODEL_DIRS", str(tmp_path) + ";" + str(tmp_path / "b"))
        roots = default_model_roots()
        assert str(tmp_path) in roots


# ---------------------------------------------------------------- 6. API 连接探测
class TestApiConnectionProbe:
    def _fake_response(self, status_code=200, payload=None, text=""):
        class _Resp:
            def __init__(self):
                self.status_code = status_code
                self._payload = payload
                self.text = text or ("" if payload is None else "json")

            def json(self):
                if self._payload is None:
                    err = "no json"
                    raise ValueError(err)
                return self._payload

        return _Resp()

    def test_success_returns_true(self, monkeypatch):
        captured = {}

        def fake_post(url, **kw):
            captured["url"] = url
            captured["kw"] = kw
            return self._fake_response(200, {"choices": [{"message": {"content": "hi"}}]})

        monkeypatch.setattr("requests.post", fake_post)
        ok, msg = probe_api_connection("https://api.deepseek.com/v1", "sk-x", "deepseek-chat")
        assert ok is True
        assert "成功" in msg
        assert captured["url"] == "https://api.deepseek.com/v1/chat/completions"
        assert captured["kw"]["headers"]["Authorization"] == "Bearer sk-x"
        assert captured["kw"]["json"]["model"] == "deepseek-chat"

    def test_http_error_shows_status_and_body(self, monkeypatch):
        monkeypatch.setattr(
            "requests.post",
            lambda url, **kw: self._fake_response(401, None, text='{"error":"bad key"}'),
        )
        ok, msg = probe_api_connection("https://api.deepseek.com/v1", "sk-bad", "m")
        assert ok is False
        assert "401" in msg
        assert "bad key" in msg

    def test_network_error_shows_exception(self, monkeypatch):
        def boom(url, **kw):
            err = "Connection refused"
            raise OSError(err)

        monkeypatch.setattr("requests.post", boom)
        ok, msg = probe_api_connection("https://api.deepseek.com/v1", "sk-x", "m")
        assert ok is False
        assert "Connection refused" in msg

    def test_missing_choices_in_payload(self, monkeypatch):
        monkeypatch.setattr("requests.post", lambda url, **kw: self._fake_response(200, {"data": []}))
        ok, msg = probe_api_connection("https://api.deepseek.com/v1", "sk-x", "m")
        assert ok is False
        assert "choices" in msg

    def test_empty_fields_returns_false_without_raise(self, monkeypatch):
        monkeypatch.setattr("requests.post", lambda url, **kw: pytest.fail("不应发请求"))
        ok, msg = probe_api_connection("", "sk-x", "m")
        assert ok is False
        assert msg


# ---------------------------------------------------------------- 7. 热切换（保存后即时生效）
class TestHotReload:
    def test_apply_env_hot_reload_resets_providers(self, monkeypatch):
        calls = []
        monkeypatch.setattr("core.config.reload_env_overrides",
                            lambda: calls.append("reload") or {"LLM_PROVIDER": "local_gguf"})
        monkeypatch.setattr("core.xiaoxi_engine.registry.reset_providers",
                            lambda: calls.append("reset"))
        snapshot = apply_env_hot_reload()
        assert snapshot == {"LLM_PROVIDER": "local_gguf"}
        assert calls == ["reload", "reset"]
