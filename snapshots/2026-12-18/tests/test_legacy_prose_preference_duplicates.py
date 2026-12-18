"""Disabling/deleting a preference ID must affect every valid duplicate."""

from __future__ import annotations

import json

from core.prose_preference_learning import (
    delete_preference,
    disable_preference,
    list_preferences,
    render_preference_context,
)


def _write_entries(project_dir, entries):
    path = project_dir / "system" / "prose_preferences.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in entries) + "\n",
        encoding="utf-8",
    )
    return path


def _entry(preference_id: str, choice: str, enabled=True):
    return {"id": preference_id, "choice": choice, "enabled": enabled, "scene": ""}


def test_disable_same_id_all_copies_removes_from_prompt(tmp_path):
    _write_entries(tmp_path, [_entry("same", "第一版"), _entry("same", "第二版")])

    target = disable_preference(tmp_path, "same")

    assert target is not None
    assert target["enabled"] is False
    assert all(item["enabled"] is False for item in list_preferences(tmp_path))
    assert render_preference_context(tmp_path) == ""


def test_delete_same_id_all_copies(tmp_path):
    _write_entries(tmp_path, [_entry("same", "第一版"), _entry("same", "第二版"), _entry("other", "保留")])

    assert delete_preference(tmp_path, "same") is True

    remaining = list_preferences(tmp_path)
    assert [item["id"] for item in remaining] == ["other"]
    assert "保留" in render_preference_context(tmp_path)


def test_delete_keeps_corrupt_lines_as_evidence(tmp_path):
    path = _write_entries(tmp_path, [_entry("same", "有效")])
    with path.open("a", encoding="utf-8") as handle:
        handle.write("{broken json\n")

    assert delete_preference(tmp_path, "same") is True

    assert "{broken json" in path.read_text(encoding="utf-8")
