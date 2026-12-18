"""P386: requirements parsing and dependency scanning reject malformed input.

The launcher feeds ``requirements.txt`` lines into import probing and pip
install commands.  ``None``/non-string rows or a non-iterable line collection
must not crash startup; valid rows, version markers and pip options keep
their exact parsing behavior.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from core import dependency_manager as dm


@pytest.mark.parametrize(
    ("row", "expected_import", "expected_package", "expected_spec"),
    [
        ("requests==2.32.3", "requests", "requests", "requests==2.32.3"),
        ("beautifulsoup4>=4.12; python_version >= '3.10'", "bs4", "beautifulsoup4", "beautifulsoup4>=4.12"),
        ("llama-cpp-python[server]==0.3.36  # local", "llama_cpp", "llama-cpp-python", "llama-cpp-python[server]==0.3.36"),
        ("--extra-index-url https://example.invalid/simple", "", "", ""),
        ("   # comment", "", "", ""),
        (None, "", "", ""),
        (7, "", "", ""),
        (b"requests==2.0", "", "", ""),
    ],
)
def test_requirement_row_parsing_ignores_non_text(
    row: Any, expected_import: str, expected_package: str, expected_spec: str
) -> None:
    assert dm._requirement_to_import_name(row) == expected_import
    assert dm._requirement_to_package_name(row) == expected_package
    assert dm._requirement_to_pip_spec(row) == expected_spec


def test_collect_pinned_specs_skips_bad_rows() -> None:
    rows: list[Any] = [
        "requests==2.32.3",
        None,
        42,
        "# note",
        "bad-no-version",
        "broken==1.0; python_version < '3.12'",
    ]
    pinned = dm._collect_pinned_specs(rows)
    assert ("requests==2.32.3", "requests", "2.32.3") in pinned
    assert all(len(item) == 3 for item in pinned)


def test_dep_parse_requirements_bad_container() -> None:
    imp, pkg, specs = dm._dep_parse_requirements(None)
    assert imp == []
    assert pkg == []
    assert specs == {}
    imp, pkg, specs = dm._dep_parse_requirements([None, "requests>=2", 9])
    assert imp == ["requests"]
    assert pkg == ["requests"]
    assert specs["requests"] == "requests>=2"


def test_scan_missing_skips_invalid_module_names(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_find_spec(name: str) -> Any:
        if name == "definitely_missing_p386":
            return None
        return object()

    monkeypatch.setattr(dm.importlib.util, "find_spec", fake_find_spec)
    names: list[Any] = ["requests", None, "", 7, "definitely_missing_p386"]
    assert dm._dep_scan_missing(names) == ["definitely_missing_p386"]


def test_classify_and_lookup_tolerate_bad_entries() -> None:
    blocking, optional = dm._dep_classify_missing([None, "requests", "aiohttp", 7])
    assert blocking == ["requests"]
    assert optional == ["aiohttp"]
    assert dm._dep_lookup_packages(None, {}) == []
    assert dm._dep_lookup_packages(["requests", None], {"requests": "requests"}) == ["requests"]


def test_resolve_requirements_path_bad_base_dir(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text("requests\n", encoding="utf-8")
    assert dm._resolve_requirements_path(tmp_path) == tmp_path / "requirements.txt"
    assert dm._resolve_requirements_path(None) == dm._resolve_requirements_path(None)
    # Non path-like values fall through to cwd/module candidates instead of
    # raising TypeError from Path().
    assert isinstance(dm._resolve_requirements_path(cast(Any, 7)), Path)


def test_auto_install_packages_skips_blank_names(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_install(pkg: str, **kwargs: Any) -> bool:
        calls.append(pkg)
        return True

    monkeypatch.setattr(dm, "_auto_install_package", fake_install)
    result = dm._auto_install_packages(cast(Any, [None, "", 7, "requests"]), pip_specs=None)
    assert calls == ["requests"]
    assert result == {"requests": True}


def test_check_and_install_missing_requirements_returns_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr(dm, "_resolve_requirements_path", lambda base: empty / "requirements.txt")
    assert dm.check_and_install_dependencies(empty) is False


def test_check_and_install_bad_base_dir_does_not_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Force the missing-requirements branch so this test never installs.
    # Force every candidate (including the module-root fallback) to be absent.
    monkeypatch.setattr(Path, "exists", lambda self: False)
    assert dm.check_and_install_dependencies(cast(Any, 7)) is False
