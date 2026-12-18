from __future__ import annotations

import json
from typing import Any, cast

from core.path_utils import PathRegistry


def _mapping(tmp_path, payload):
    path = tmp_path / "paths.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_non_dict_forward_mapping_is_ignored_and_registration_still_works(tmp_path):
    path = _mapping(tmp_path, {"forward": ["bad"], "reverse": {}})
    registry = PathRegistry(path)

    safe = registry.register("新章节.txt")

    assert safe == "新章节.txt"
    assert registry.lookup_safe("新章节.txt") == safe
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["forward"] == {"新章节.txt": safe}


def test_invalid_entries_are_filtered_and_reverse_is_rebuilt(tmp_path):
    path = _mapping(tmp_path, {
        "forward": {"旧名.txt": "safe.txt", 123: None, "坏值": 456},
        "reverse": {"stale.txt": "错误来源"},
    })
    registry = PathRegistry(path)

    assert registry.lookup_safe("旧名.txt") == "safe.txt"
    assert registry.lookup_original("safe.txt") == "旧名.txt"
    assert registry.lookup_original("stale.txt") is None
    assert registry.lookup_safe(cast(Any, 123)) is None


def test_duplicate_safe_names_keep_one_consistent_reverse_mapping(tmp_path):
    path = _mapping(tmp_path, {"forward": {"甲": "same", "乙": "same"}, "reverse": {}})
    registry = PathRegistry(path)

    assert registry.lookup_safe("甲") == "same"
    assert registry.lookup_safe("乙") == "same"
    assert registry.lookup_original("same") in {"甲", "乙"}


def test_none_mapping_file_does_not_crash():
    registry = PathRegistry(None)

    assert registry.register("a.txt") == "a.txt"
    assert registry.lookup_original("a.txt") == "a.txt"
