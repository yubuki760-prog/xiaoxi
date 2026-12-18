"""CrossChapterMemory file-path handling must not lose valid persisted state."""

from __future__ import annotations

import json

from core.deep_context_awareness import CrossChapterMemory


def test_save_bare_filename_uses_current_directory(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    memory = CrossChapterMemory()
    memory.record_event("主角进入古城", chapter_num=1)

    memory.save("memory.json")

    saved = tmp_path / "memory.json"
    assert saved.is_file()
    payload = json.loads(saved.read_text(encoding="utf-8"))
    assert payload["event_log"][0]["description"] == "主角进入古城"

    restored = CrossChapterMemory()
    restored.load(str(saved))
    assert restored.event_log[0]["description"] == "主角进入古城"


def test_failed_partial_load_keeps_previous_memory(tmp_path) -> None:
    memory = CrossChapterMemory()
    memory.record_event("已有记忆", chapter_num=3)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps({
        "fragments": [{"content": "缺少必填字段"}],
        "event_log": [{"description": "不应覆盖旧状态"}],
    }), encoding="utf-8")

    memory.load(str(path))

    assert [event["description"] for event in memory.event_log] == ["已有记忆"]
    assert len(memory.fragments) == 1
