from __future__ import annotations

import json
from typing import Any, cast

import pytest

from core.outline_repository_mixin import OutlineRepositoryMixin


class _Repository(OutlineRepositoryMixin):
    def __init__(self, path):
        self.path = str(path)
        self._outline_exists_cache = {}
        self._outline_content_cache = {}
        self._hard_probe_cooldown = {}
        self._hard_probe_cooldown_secs = 60
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _machine_outline_path(self, task_id):
        return self.path


@pytest.mark.parametrize("payload", [[], ["bad"], "outline", 42, None])
def test_standard_read_rejects_non_mapping_root(tmp_path, payload):
    path = tmp_path / "outline.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    repo = _Repository(path)

    hit, result = repo._read_outline_at("t1", str(path), False)

    assert hit is True
    assert result is None
    assert repo._outline_exists_cache["t1"] is False
    assert "t1" not in repo._outline_content_cache


def test_standard_read_accepts_mapping_and_check_only(tmp_path):
    path = tmp_path / "outline.json"
    path.write_text(json.dumps({"title": "书", "chapters": []}), encoding="utf-8")
    repo = _Repository(path)

    hit, result = repo._read_outline_at("t1", str(path), False)
    assert hit is True
    assert result["title"] == "书"

    hit, checked = repo._read_outline_at("t1", str(path), True)
    assert hit is True
    assert checked == {"exists": True}


def test_summary_does_not_crash_on_non_mapping_cached_outline(tmp_path):
    path = tmp_path / "outline.json"
    repo = _Repository(path)
    cast(Any, repo).get_outline = lambda task_id: ["bad"]

    assert repo.get_outline_summary("t1") is None
