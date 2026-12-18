"""AC 追踪的路径清洗、内联映射与任务级显式映射解析。"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import NoReturn

KEYS = ("implementation", "tests", "evidence")


def _fail(message: str) -> NoReturn:
    raise ValueError(message)


def _dedupe(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(v for v in values if v))


def _clean_path(raw: str) -> str:
    value = raw.strip().strip("`\"'<>").replace("\\", "/")
    value = re.sub(r"::.*$", "", value)
    value = re.sub(r"[:#]\d+(?::\d+)?$", "", value)
    value = value.rstrip(".,;:!?)]}。，；：！？、）】")
    while value.startswith("./"):
        value = value[2:]
    return value


def _explicit_maps(text: str) -> dict[int, dict[str, list[str]]]:
    result: dict[int, dict[str, list[str]]] = {}
    for comment in re.findall(r"<!--(.*?)-->", text, re.DOTALL):
        match = re.match(r"\s*ac-trace:\s*AC-(\d+)\b(.*)$", comment, re.IGNORECASE | re.DOTALL)
        if not match:
            continue
        number = int(match.group(1))
        body = match.group(2)
        mapped = result.setdefault(number, {})
        for key in KEYS:
            pattern = re.compile(
                rf"\b{key}\s*=\s*(.*?)(?=\b(?:implementation|tests|evidence)\s*=|$)",
                re.IGNORECASE | re.DOTALL,
            )
            found = pattern.search(body)
            if found:
                values = [_clean_path(part) for part in found.group(1).split(";")]
                mapped[key] = [v for v in values if v]
    return result


def _mapping_number(path: Path, ac_id: str, entries: dict, ac_numbers: set[int]) -> int:
    match = re.fullmatch(r"AC-(\d+)", str(ac_id), re.IGNORECASE)
    if not match:
        _fail(f"{path.name} 含无效 AC 编号: {ac_id!r}")
    number = int(match.group(1))
    if number in entries:
        _fail(f"{path.name} 含重复 AC 编号: {ac_id}")
    if number not in ac_numbers:
        _fail(f"{path.name} 含 spec.md 不存在的 AC-{number:02d}")
    return number


def _parse_entry(path: Path, ac_id: str, raw_entry: object) -> dict[str, list[str]]:
    if not isinstance(raw_entry, dict):
        _fail(f"{path.name} {ac_id} 必须是对象")
    entry: dict[str, list[str]] = {}
    for category, raw_paths in raw_entry.items():
        if category not in KEYS:
            _fail(f"{path.name} {ac_id} 含未知类别: {category}")
        if not isinstance(raw_paths, list) or not all(isinstance(v, str) for v in raw_paths):
            _fail(f"{path.name} {ac_id}.{category} 必须是字符串数组")
        values = [_clean_path(v) for v in raw_paths]
        if any(not value for value in values):
            _fail(f"{path.name} {ac_id}.{category} 含空路径")
        entry[category] = _dedupe(values)
    return entry


def _load_task_mapping(path: Path, ac_numbers: set[int]) -> dict:
    """读取任务级显式映射；任何结构或过期编号错误都失败关闭。"""
    if not path.is_file():
        return {"mode": "heuristic", "entries": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        message = f"无法读取 {path.name}: {exc}"
        raise ValueError(message) from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        _fail(f"{path.name} 必须是 schema_version=1 的对象")
    mode = payload.get("mapping_mode")
    if mode not in {"explicit_only", "explicit_overrides"}:
        _fail(f"{path.name} mapping_mode 无效: {mode!r}")
    raw_acs = payload.get("acs")
    if not isinstance(raw_acs, dict):
        _fail(f"{path.name} 缺少 acs 对象")
    entries: dict[int, dict[str, list[str]]] = {}
    for ac_id, raw_entry in raw_acs.items():
        number = _mapping_number(path, ac_id, entries, ac_numbers)
        entries[number] = _parse_entry(path, ac_id, raw_entry)
    return {"mode": mode, "entries": entries}


def _path_exists(root: Path, path: str) -> bool:
    candidate = Path(path)
    return candidate.exists() if candidate.is_absolute() else (root / candidate).exists()


def _apply_existence(root: Path, item: dict) -> None:
    checks: list[dict] = []
    missing_paths: dict[str, list[str]] = {}
    missing: list[str] = []
    for category in KEYS:
        absent = []
        for path in item[category]:
            exists = _path_exists(root, path)
            checks.append({"category": category, "path": path, "exists": exists})
            if not exists:
                absent.append(path)
        missing_paths[category] = absent
        if not item[category] or absent:
            missing.append(category)
    item["missing_paths"] = missing_paths
    item["missing"] = missing
    item["path_checks"] = checks
    item["stale_evidence"] = missing_paths["evidence"]
    if not item["evidence"]:
        item["evidence_state"] = "missing"
    elif item["stale_evidence"]:
        item["evidence_state"] = "stale"
    else:
        item["evidence_state"] = "present"
    item["current_verification"] = "not_run"
    item["trace_complete"] = not missing
