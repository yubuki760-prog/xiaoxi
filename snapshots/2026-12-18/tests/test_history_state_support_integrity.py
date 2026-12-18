from __future__ import annotations

import json
from typing import Any

import pytest

from core.ai_controller_history_state_mixin import AIHistoryStateMixin
from core.ai_controller_history_state_support import (
    _load_state_files_read_conflict,
)
from core.ai_controller_intent_state_mixin import AIIntentStateMixin


def _write(path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_conflict_non_mapping_root_falls_back_to_pending(tmp_path, monkeypatch):
    conflict = tmp_path / "conflict_state.json"
    _write(conflict, ["not", "a", "mapping"])
    monkeypatch.setattr("core.config.CONFLICT_FILE", str(conflict), raising=False)
    result: dict[str, Any] = {}

    _load_state_files_read_conflict(result, str(tmp_path))

    assert result["conflict"] == {"statement": "核心冲突待定义", "status": "pending"}


class _StateHost(AIHistoryStateMixin):
    def __init__(self):
        self.logs = []
        self._state_cache = None

    def _log(self, message, level="INFO", *args, **kwargs):
        self.logs.append((level, message))


def _host_with_files(tmp_path, monkeypatch, character: Any, world: Any):
    char = tmp_path / "character_state.json"
    world_file = tmp_path / "world_state.json"
    _write(char, character)
    _write(world_file, world)
    monkeypatch.setattr("core.config.STATE_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr("core.config.CHARACTER_FILE", str(char), raising=False)
    monkeypatch.setattr("core.config.WORLD_FILE", str(world_file), raising=False)
    return _StateHost()


def test_core_character_non_mapping_is_rejected(tmp_path, monkeypatch):
    host = _host_with_files(tmp_path, monkeypatch, ["bad"], {"location": "城中"})

    with pytest.raises(ValueError, match="角色状态根对象必须是字典"):
        host._load_state_files()


def test_core_world_non_mapping_is_rejected(tmp_path, monkeypatch):
    host = _host_with_files(tmp_path, monkeypatch, {"name": "主角"}, "bad")

    with pytest.raises(ValueError, match="世界状态根对象必须是字典"):
        host._load_state_files()


class _ConfirmHost(_StateHost, AIIntentStateMixin):
    def _check_precond_ready(self):
        return True

    def _set_creation_allowed(self, allowed: bool, reason: str = "") -> None:
        self.creation_allowed = allowed


def test_precond_confirm_survives_non_mapping_conflict(tmp_path, monkeypatch):
    host = _ConfirmHost()
    char = tmp_path / "character_state.json"
    world = tmp_path / "world_state.json"
    conflict = tmp_path / "conflict_state.json"
    _write(char, {"name": "主角", "health": 100, "belief": "求真"})
    _write(world, {"current_time": "夜", "location": "城中"})
    _write(conflict, ["bad"])
    monkeypatch.setattr("core.config.STATE_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr("core.config.CHARACTER_FILE", str(char), raising=False)
    monkeypatch.setattr("core.config.WORLD_FILE", str(world), raising=False)
    monkeypatch.setattr("core.config.CONFLICT_FILE", str(conflict), raising=False)

    result = host._handle_precond_confirm("确认")

    assert result["action"] == "chat"
    assert "前置准备已完成" in result["explanation"]
    assert host.creation_allowed is True
