#!/usr/bin/env python3
"""故障签名检索（compat_toolset_20261012 · 工具3）。

强约束（AGENTS.md 索引规则）：任何「报错/异常/假正常」类诊断，第一动作是
`python tools/fault_lookup.py <报错关键词>` 查签名库；命中先按签名验证根因，
未命中才走 llm-model-load-diagnosis Skill / code_explore 取证；修复闭环后
必须向 test_output/fault_signatures.json 追加一条签名。

用法：
    python tools/fault_lookup.py wrong number of tensors
    python tools/fault_lookup.py GBK            # 多关键词 AND 匹配
    python tools/fault_lookup.py --list         # 列全部签名 id+signature 首行
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

SIG_PATH = Path(__file__).resolve().parent.parent / "test_output" / "fault_signatures.json"


def _print_entry(e: dict) -> None:
    print("=" * 70)
    for field in ("id", "signature", "root_cause", "fix", "verify", "date"):
        print(f"{field}: {e.get(field, '')}")


def _list_entries(entries: list[dict]) -> int:
    for e in entries:
        print(f"{e['id']}  {e['signature'][:90]}")
    print(f"TOTAL {len(entries)}")
    return 0


def _load_entries() -> list[dict] | None:
    if not SIG_PATH.is_file():
        print("FAIL 签名库不存在:", SIG_PATH)
        return None
    return json.loads(SIG_PATH.read_text(encoding="utf-8")).get("entries", [])


def _keywords(argv: list[str]) -> list[str] | None:
    kws = [k.lower() for k in argv if not k.startswith("-")]
    return kws or None


def _match(entries: list[dict], kws: list[str]) -> list[dict]:
    blob = {e["id"]: json.dumps(e, ensure_ascii=False).lower() for e in entries}
    return [e for e in entries if all(k in blob[e["id"]] for k in kws)]


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")
    if "--help" in argv or "-h" in argv:
        print("用法: fault_lookup.py <关键词...> 或 --list")
        return 0
    entries = _load_entries()
    if entries is None:
        return 2
    if "--list" in argv:
        return _list_entries(entries)
    kws = _keywords(argv)
    if kws is None:
        print("用法: fault_lookup.py <关键词...> 或 --list")
        return 2
    hits = _match(entries, kws)
    if not hits:
        print(f"NO-HIT 关键词={kws}；走 Skill/取证流程，闭环后补签名")
        return 1
    for e in hits:
        _print_entry(e)
    print(f"HITS {len(hits)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
