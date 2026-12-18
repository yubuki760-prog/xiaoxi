"""回归测试 manifest：分片所有权、schema 校验与总闸命令重建。"""
from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

SCHEMA_VERSION = 2
GROUP_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,80}$")


class ManifestError(ValueError):
    pass


def load_manifests(directory: Path) -> list[dict[str, Any]]:
    if not directory.is_dir():
        msg = f"manifest 目录不存在: {directory}"
        raise ManifestError(msg)
    groups: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            msg = f"manifest 损坏: {path.name}: {exc}"
            raise ManifestError(msg) from exc
        _validate(payload, path)
        group = payload["group"]
        if group in groups:
            msg = f"manifest group 重复: {group}"
            raise ManifestError(msg)
        groups[group] = payload
    if not groups:
        msg = "没有任何回归 manifest"
        raise ManifestError(msg)
    return [groups[key] for key in sorted(groups)]


def _require(condition: bool, path: Path, message: str) -> None:
    if not condition:
        detail = f"{path.name}: {message}"
        raise ManifestError(detail)


def _valid_test_path(item: str) -> bool:
    if not item or "\\" in item or item.startswith("/") or Path(item).is_absolute():
        return False
    parts = PurePosixPath(item).parts
    return (len(parts) >= 2 and parts[0] == "tests" and ".." not in parts
            and "." not in parts and item.endswith(".py"))


def _validate_owned(tests: list[str], owned: Any, path: Path,
                    allow_repeated: bool = False) -> None:
    valid_owned = isinstance(owned, list) and all(isinstance(item, str) for item in owned)
    _require(valid_owned, path, "owned_tests 非法")
    assert isinstance(owned, list)
    unique_owned = len(set(owned)) == len(owned)
    contained = all(item in tests for item in owned)
    _require(unique_owned and contained, path, "owned_tests 重复或不在 tests 中")
    repeated = set(tests) - set(owned)
    _require(not repeated or allow_repeated, path,
             f"非自有测试需显式 allow_repeated_tests=true: {sorted(repeated)[:5]}")


def _validate_tests(payload: dict[str, Any], path: Path) -> None:
    tests = payload.get("tests")
    valid_tests = isinstance(tests, list) and bool(tests) and all(
        isinstance(item, str) and _valid_test_path(item) for item in tests
    )
    _require(valid_tests, path, "tests 必须是非空字符串数组")
    assert isinstance(tests, list)
    _require(len(set(tests)) == len(tests), path, "tests 组内重复")
    allow_repeated = payload.get("allow_repeated_tests", False)
    _require(isinstance(allow_repeated, bool), path, "allow_repeated_tests 必须为布尔值")
    _validate_owned(tests, payload.get("owned_tests", tests), path, allow_repeated)


def _validate(payload: dict[str, Any], path: Path) -> None:
    _require(payload.get("schema_version") == SCHEMA_VERSION, path, "schema_version 必须为 2")
    _require(bool(GROUP_RE.match(str(payload.get("group", "")))), path, "group 非法")
    _require(bool(str(payload.get("name") or "").strip()), path, "缺少 name")
    _require(bool(str(payload.get("purpose") or "").strip()), path, "缺少 purpose")
    timeout = payload.get("timeout_seconds")
    valid_timeout = isinstance(timeout, int) and not isinstance(timeout, bool) \
        and 1 <= timeout <= 3600
    _require(valid_timeout, path, "timeout_seconds 非法")
    _validate_tests(payload, path)
    options = payload.get("pytest_args", ["--tb=short"])
    _require(isinstance(options, list) and all(isinstance(item, str) for item in options),
             path, "pytest_args 非法")


def collect_test_assets(groups: list[dict[str, Any]]) -> dict[str, list[str]]:
    ownership: dict[str, list[str]] = {}
    for group in groups:
        for test in group.get("owned_tests", group["tests"]):
            if not _valid_test_path(test):
                msg = f"非法测试资产路径: {test}"
                raise ManifestError(msg)
            ownership.setdefault(test, []).append(group["group"])
    duplicates = {test: owners for test, owners in ownership.items() if len(owners) > 1}
    if duplicates:
        msg = f"测试跨 group 重复归属: {duplicates}"
        raise ManifestError(msg)
    return ownership


def command_for(group: dict[str, Any], python: str) -> list[str]:
    return [python, "-m", "pytest", *group["tests"], *group.get("pytest_args", ["--tb=short"])]


def fingerprint_group_for(test_path: str) -> str:
    if test_path.startswith("tests/"):
        relative = test_path[len("tests/"):]
        top = relative.split("/", 1)[0]
        if top.startswith("test_") and top.endswith(".py"):
            return top[:-3]
        return top or "root"
    return "anchors"


def write_group(path: Path, *, group: str, name: str, purpose: str,
                tests: list[str], timeout_seconds: int = 180,
                pytest_args: list[str] | None = None) -> None:
    payload = {
        "schema_version": SCHEMA_VERSION, "group": group, "name": name,
        "purpose": purpose, "timeout_seconds": timeout_seconds,
        "tests": tests, "pytest_args": pytest_args or ["--tb=short"],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
