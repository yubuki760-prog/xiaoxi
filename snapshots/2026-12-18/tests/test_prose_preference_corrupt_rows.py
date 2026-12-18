"""偏好 JSONL 的损坏字节/无效记录不得中断读取或在清理时被抹掉。"""
from __future__ import annotations

import json

from core.prose_preference_learning import (
    delete_preference,
    disable_preference,
    list_preferences,
    preferences_path,
)


def _entry(preference_id: str, choice: str) -> bytes:
    return (json.dumps({"id": preference_id, "choice": choice, "enabled": True}) + "\n").encode("utf-8")


def _write_raw(project_dir, payload: bytes):
    path = preferences_path(project_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def test_invalid_utf8_line_is_skipped_without_hiding_valid_preferences(tmp_path):
    _write_raw(tmp_path, b"\xff\xfe broken\n" + _entry("p1", "用动作承接情绪"))

    items = list_preferences(tmp_path)

    assert len(items) == 1
    assert items[0]["id"] == "p1"


def test_disabling_valid_row_preserves_corrupt_bytes_as_evidence(tmp_path):
    path = _write_raw(tmp_path, b"\xff\xfe broken\n" + _entry("p1", "少解释"))

    assert disable_preference(tmp_path, "p1") is not None

    raw = path.read_bytes()
    assert raw.startswith(b"\xff\xfe broken\n")
    valid = [json.loads(line) for line in raw.decode("utf-8", errors="replace").splitlines()[1:]]
    assert valid[-1]["id"] == "p1"
    assert valid[-1]["enabled"] is False


def test_delete_keeps_malformed_and_non_record_lines(tmp_path):
    path = _write_raw(
        tmp_path,
        b"not-json\n"
        + b"[1,2,3]\n"
        + json.dumps({"choice": "缺少id"}, ensure_ascii=False).encode() + b"\n"
        + _entry("p1", "删除我"),
    )

    assert delete_preference(tmp_path, "p1") is True

    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[:3] == ["not-json", "[1,2,3]", '{"choice": "缺少id"}']
    assert len(lines) == 3


def test_duplicate_ids_are_all_disabled_or_deleted_without_touching_others(tmp_path):
    _write_raw(tmp_path, _entry("same", "第一条") + _entry("same", "第二条") + _entry("other", "保留"))

    disable_preference(tmp_path, "same")
    items = list_preferences(tmp_path)
    same = [item for item in items if item["id"] == "same"]
    assert len(same) == 2
    assert all(item["enabled"] is False for item in same)
    assert next(item for item in items if item["id"] == "other")["enabled"] is True

    assert delete_preference(tmp_path, "same") is True
    items = list_preferences(tmp_path)
    assert [item["id"] for item in items] == ["other"]
