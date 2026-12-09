#!/usr/bin/env python3
"""故障签名库契约闸（compat_toolset_20261012 · 工具3 的防线）。

校验 test_output/fault_signatures.json：可解析、条目数 >= 下限、每条含
id/signature/root_cause/fix/verify/date 六字段、id 唯一。
防签名库被清空/空壳化（对等回归资产契约引擎对 tests/ 的保护语义）。
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

SIG_PATH = Path(__file__).resolve().parent.parent / "test_output" / "fault_signatures.json"
MIN_ENTRIES = 7
REQUIRED = ("id", "signature", "root_cause", "fix", "verify", "date")


def _entries_error(data: dict) -> str | None:
    entries = data.get("entries")
    if not isinstance(entries, list):
        return "签名库缺 entries 数组"
    if len(entries) < MIN_ENTRIES:
        return f"签名条目 {len(entries)} < 下限 {MIN_ENTRIES}（禁止清空/空壳化）"
    ids = [e.get("id") for e in entries]
    if len(ids) != len(set(ids)):
        return "签名 id 重复"
    for e in entries:
        missing = [k for k in REQUIRED if not str(e.get(k, "")).strip()]
        if missing:
            return f"签名 {e.get('id', '?')} 缺字段: {missing}"
    return None


def main() -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")
    if not SIG_PATH.is_file():
        print(f"✗ 签名库不存在: {SIG_PATH}")
        return 1
    try:
        data = json.loads(SIG_PATH.read_text(encoding="utf-8"))
    except ValueError as exc:
        print(f"✗ 签名库 JSON 解析失败: {exc}")
        return 1
    err = _entries_error(data)
    if err:
        print(f"✗ {err}")
        return 1
    print(f"✓ 故障签名库契约通过：{len(data['entries'])} 条，字段完备")
    print("FAULT-SIGNATURES-OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
