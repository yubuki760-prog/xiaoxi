"""测试：launcher profile 损坏/丢键覆盖保护（GI-20261217-014333-685ff1）。

回归目标：
1. save_profile 覆盖损坏或含未知键的旧文件前必须先备份原文；
2. 备份失败时不得继续覆盖（防止唯一证据丢失）；
3. 正常全键保存不产生备份；
4. 启动校准 reconcile_profile_provider 自动回写路径同样保底（GI 证据路径）。
"""
from __future__ import annotations

import json
from pathlib import Path

from launcher import store


def _profile_path(root: Path) -> Path:
    return root / "data" / "config" / "launcher_profile.json"


def _write_raw(root: Path, raw: str) -> None:
    p = _profile_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(raw, encoding="utf-8")


def _backups(root: Path) -> list[Path]:
    return sorted(_profile_path(root).parent.glob("launcher_profile.json.corrupted_*.bak"))


def test_save_profile_backs_up_corrupt_original_before_overwrite(tmp_path):
    _write_raw(tmp_path, "{not-json")

    store.save_profile(tmp_path, {"llm_provider": "deepseek"})

    baks = _backups(tmp_path)
    assert baks, "覆盖损坏文件前必须留下备份"
    assert baks[0].read_text(encoding="utf-8") == "{not-json", "备份必须保留损坏原文逐字节内容"
    saved = json.loads(_profile_path(tmp_path).read_text(encoding="utf-8"))
    assert saved["llm_provider"] == "deepseek"


def test_save_profile_backs_up_unknown_keys_before_dropping(tmp_path):
    _write_raw(tmp_path, json.dumps(
        {"llm_provider": "deepseek", "future_key": "keep-me"}, ensure_ascii=False))

    store.save_profile(tmp_path, {"llm_provider": "deepseek"})

    baks = _backups(tmp_path)
    assert baks, "丢弃未知键前必须备份原文"
    assert "keep-me" in baks[0].read_text(encoding="utf-8"), "未知键必须保留在备份里"
    assert "future_key" not in _profile_path(tmp_path).read_text(encoding="utf-8")


def test_clean_full_key_save_creates_no_backup(tmp_path):
    store.save_profile(tmp_path, dict(store.DEFAULT_PROFILE))
    assert _backups(tmp_path) == [], "首次写入无旧文件，不应产生备份"

    store.save_profile(tmp_path, {**store.DEFAULT_PROFILE, "temperature": 0.8})

    assert _backups(tmp_path) == [], "新数据包含旧文件全部键时属于正常保存，不产生备份"


def test_backup_failure_blocks_overwrite(tmp_path, monkeypatch):
    _write_raw(tmp_path, '{"broken": ')
    original = _profile_path(tmp_path).read_text(encoding="utf-8")

    real_write_bytes = Path.write_bytes

    def fake_write_bytes(self, *args, **kwargs):
        if ".corrupted_" in self.name:
            raise OSError("模拟备份失败")
        return real_write_bytes(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_bytes", fake_write_bytes)

    try:
        store.save_profile(tmp_path, {"llm_provider": "deepseek"})
    except OSError:
        pass
    else:
        raise AssertionError("备份失败时 save_profile 应当报错而不是静默覆盖")

    assert _profile_path(tmp_path).read_text(encoding="utf-8") == original, \
        "备份失败不得覆盖原文件，损坏原文是唯一证据"


def test_reconcile_writeback_after_corrupt_load_preserves_original_bytes(tmp_path):
    raw = '{"broken": '
    _write_raw(tmp_path, raw)
    (tmp_path / ".env").write_text("LLM_PROVIDER=deepseek\n", encoding="utf-8")

    profile = store.reconcile_profile_provider(tmp_path)

    assert profile["llm_provider"] == "deepseek"
    baks = _backups(tmp_path)
    assert baks, "启动校准自动回写损坏文件前必须备份"
    assert baks[0].read_text(encoding="utf-8") == raw
    assert json.loads(_profile_path(tmp_path).read_text(encoding="utf-8"))["llm_provider"] == "deepseek"


def test_load_profile_corrupt_returns_default_merged(tmp_path):
    _write_raw(tmp_path, "{not-json")

    prof = store.load_profile(tmp_path)

    assert set(store.DEFAULT_PROFILE).issubset(prof)
    assert prof["llm_provider"] == store.DEFAULT_PROFILE["llm_provider"]


def test_load_profile_keeps_unknown_keys(tmp_path):
    _write_raw(tmp_path, json.dumps({"llm_provider": "deepseek", "future_key": "x"}))

    prof = store.load_profile(tmp_path)

    assert prof["future_key"] == "x", "未知键在载入合并时必须原样保留"
