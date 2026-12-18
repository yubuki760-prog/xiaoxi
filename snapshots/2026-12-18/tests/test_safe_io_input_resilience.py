"""P393: safe I/O helpers must keep their non-throwing boundary.

Malformed path components, size limits, glob patterns and space requirements
should fall back cleanly instead of raising from the shared persistence layer.
Valid sanitization and JSON loading behavior is unchanged.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from core import safe_io


@pytest.mark.parametrize("name", [None, 7, b"abc", "", "   ", "../evil"])
def test_sanitize_component_bad_inputs(name: Any) -> None:
    result = safe_io.sanitize_path_component(name)
    assert isinstance(result, str)
    assert result
    assert "/" not in result
    assert "\\" not in result
    assert ".." not in result


def test_sanitize_length_invalid_max() -> None:
    assert safe_io.sanitize_path_component("书名", max_length=cast(Any, None))
    assert safe_io.sanitize_path_component("abcdef", max_length=0) == "unnamed"
    assert safe_io.sanitize_path_component("abcdef", max_length=2) == "ab"


def test_safe_load_json_bad_size_and_path(tmp_path: Path) -> None:
    path = tmp_path / "a.json"
    path.write_text('{"a": 1}', encoding="utf-8")
    assert safe_io.safe_load_json(path) == {"a": 1}
    assert safe_io.safe_load_json(path, max_size_mb=cast(Any, None), default={"d": 1}) == {"a": 1}
    assert safe_io.safe_load_json(path, max_size_mb=float("nan"), default={"d": 1}) == {"d": 1}
    assert safe_io.safe_load_json(path, max_size_mb=-1, default={"d": 1}) == {"d": 1}
    assert safe_io.safe_load_json(cast(Any, 7), default={"d": 1}) == {"d": 1}
    assert safe_io.safe_load_json(tmp_path / "missing.json", default=[]) == []


def test_safe_directory_bad_pattern_and_space(tmp_path: Path) -> None:
    directory = safe_io.SafeDirectory(tmp_path)
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    assert directory.list_files("*.json") == [tmp_path / "a.json"]
    assert directory.list_files(cast(Any, None)) == []
    assert directory.list_files("../../*") == []
    assert directory.ensure_space(-1) is True
    assert directory.ensure_space(0, safety_factor=0) is True


def test_checksum_bad_algorithm() -> None:
    assert safe_io._calculate_checksum(b"abc", "sha256")
    with pytest.raises(ValueError, match="not-an-algorithm"):
        safe_io._calculate_checksum(b"abc", "not-an-algorithm")
