"""ty/pyrefly 执行器；从 code_quality_scan 拆出以控制巨型文件体积。"""
from __future__ import annotations

import json
from collections import Counter
from typing import Any


def dedup_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按文件、行、规则和消息去重，保持原始顺序。"""
    seen: set[tuple[Any, ...]] = set()
    result: list[dict[str, Any]] = []
    for record in records:
        key = (record.get("file"), record.get("line"), record.get("code"), record.get("message"))
        if key in seen:
            continue
        seen.add(key)
        result.append(record)
    return result


def _ty_records(scan: Any, items: Any) -> tuple[list[dict[str, Any]], Counter, Counter]:
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        code = item.get("check_name") or "?"
        location = item.get("location") or {}
        path = scan._rel(location.get("path", ""))
        begin = ((location.get("positions") or {}).get("begin") or {})
        by_code[code] += 1
        counts[f"ty|{path}|{code}"] += 1
        records.append({"file": path, "line": begin.get("line") or 0, "code": code,
                        "severity": item.get("severity", ""),
                        "message": (item.get("description") or "").replace("\n", " ").strip()})
    return records, by_code, counts


def _pyrefly_records(scan: Any, data: Any) -> tuple[list[dict[str, Any]], Counter, Counter]:
    errors = data.get("errors") if isinstance(data, dict) else data
    if not isinstance(errors, list):
        errors = []
    by_code: Counter = Counter()
    counts: Counter = Counter()
    records: list[dict[str, Any]] = []
    for error in errors:
        code = error.get("name") or "?"
        path = scan._rel(error.get("path", ""))
        by_code[code] += 1
        counts[f"pyrefly|{path}|{code}"] += 1
        message = error.get("concise_description") or error.get("description") or ""
        records.append({"file": path, "line": error.get("line") or 0, "code": code,
                        "severity": error.get("severity", ""),
                        "message": message.replace("\n", " ").strip()})
    return records, by_code, counts


def run_ty(scan: Any, cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """ty（Astral）：极速类型检查器，补无注解函数体检查盲区。"""
    exe = scan._script_exe("ty")
    if not exe:
        return {"tool": "ty", "available": False,
                "error": "ty 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    config = scan._tool_cfg(cfg, "ty")
    cmd = [exe, "check", "--output-format", "gitlab", "--no-progress",
           "--color", "never", "--python", scan._python_exe(), *targets]
    proc = scan._run(cmd, timeout=int(config.get("timeout", 900)))
    raw = scan._first_json(proc.stdout or "", "[]")
    try:
        items = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = scan._looks_unavailable(proc)
        return {"tool": "ty", "available": False,
                "error": bad or f"ty JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    records, by_code, counts = _ty_records(scan, items)
    if not records:
        from quality_tool_failures import failed_without_diagnostics

        failed = failed_without_diagnostics("ty", proc)
        if failed:
            return failed
    return scan._finalize("ty", records, by_code, counts, cfg["scan"]["max_items"])


def run_pyrefly(scan: Any, cfg: dict[str, Any], targets: list[str]) -> dict[str, Any]:
    """pyrefly：独立类型推理引擎交叉验证。"""
    exe = scan._script_exe("pyrefly")
    if not exe:
        return {"tool": "pyrefly", "available": False,
                "error": "pyrefly 可执行文件未找到（.venv/.runtime Scripts 均无）"}
    config = scan._tool_cfg(cfg, "pyrefly")
    cmd = [exe, "check", "--output-format", "json", "--summary=none",
           "--python-interpreter-path", scan._python_exe(), *targets]
    proc = scan._run(cmd, timeout=int(config.get("timeout", 900)))
    raw = scan._first_json(proc.stdout or "", "{}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        bad = scan._looks_unavailable(proc)
        return {"tool": "pyrefly", "available": False,
                "error": bad or f"pyrefly JSON 解析失败：{exc}",
                "raw_tail": (raw + (proc.stderr or ""))[-800:]}
    records, by_code, counts = _pyrefly_records(scan, data)
    if not records:
        from quality_tool_failures import failed_without_diagnostics

        failed = failed_without_diagnostics("pyrefly", proc)
        if failed:
            return failed
    return scan._finalize("pyrefly", records, by_code, counts, cfg["scan"]["max_items"])
