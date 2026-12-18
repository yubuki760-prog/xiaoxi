from __future__ import annotations

import json

from core.world_state_manager_v2 import WorldStateManagerV2


def _manager(tmp_path, world=None, characters=None):
    system = tmp_path / "system"
    system.mkdir(exist_ok=True)
    if world is not None:
        (system / "world_state.json").write_text(json.dumps(world, ensure_ascii=False), encoding="utf-8")
    if characters is not None:
        (system / "character_states.json").write_text(json.dumps(characters, ensure_ascii=False), encoding="utf-8")
    return WorldStateManagerV2(str(tmp_path), log_callback=lambda *args, **kwargs: None)


def test_missing_conflict_and_event_lists_are_initialized(tmp_path):
    manager = _manager(tmp_path, {"current_time": "第二日"})

    manager.update_state(add_conflict={"id": "c1", "description": "旧案"}, add_event="发现钥匙")

    state = json.loads((tmp_path / "system" / "world_state.json").read_text(encoding="utf-8"))
    assert state["current_time"] == "第二日"
    assert state["active_conflicts"] == [{"id": "c1", "description": "旧案"}]
    assert state["recent_events"][-1]["event"] == "发现钥匙"


def test_non_dict_conflicts_are_skipped_when_resolving(tmp_path):
    manager = _manager(tmp_path, {"active_conflicts": ["bad", {"id": "c1"}], "recent_events": [None]})

    manager.update_state(resolve_conflict="c1", add_event="新事件")
    summary = manager.get_context_summary()

    state = json.loads((tmp_path / "system" / "world_state.json").read_text(encoding="utf-8"))
    assert state["active_conflicts"] == ["bad"]
    assert "新事件" in summary


def test_context_tolerates_non_string_characters_and_bad_events(tmp_path):
    manager = _manager(tmp_path, {
        "characters_present": ["林默", 123, None],
        "active_conflicts": ["bad", {"description": "旧案"}],
        "recent_events": [None, {"event": "发现钥匙"}],
    })

    summary = manager.get_context_summary()

    assert "林默" in summary
    assert "旧案" in summary
    assert "发现钥匙" in summary


def test_corrupt_world_file_is_archived_not_silently_overwritten(tmp_path):
    system = tmp_path / "system"
    system.mkdir()
    path = system / "world_state.json"
    path.write_text("{bad json", encoding="utf-8")
    manager = WorldStateManagerV2(str(tmp_path), log_callback=lambda *args, **kwargs: None)

    manager.update_state(current_location="修复室")

    archives = list(system.glob("world_state.json.corrupt-*"))
    assert len(archives) == 1
    assert archives[0].read_text(encoding="utf-8") == "{bad json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["current_location"] == "修复室"


def test_corrupt_character_store_does_not_overwrite_original(tmp_path):
    system = tmp_path / "system"
    system.mkdir()
    path = system / "character_states.json"
    path.write_text("[]", encoding="utf-8")
    manager = WorldStateManagerV2(str(tmp_path), log_callback=lambda *args, **kwargs: None)

    manager.update_character_state("林默", location="修复室")

    assert not path.exists()
    archives = list(system.glob("character_states.json.corrupt-*"))
    assert len(archives) == 1
    assert archives[0].read_text(encoding="utf-8") == "[]"
