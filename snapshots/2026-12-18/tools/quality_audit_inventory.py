"""只读输出质检目录、覆盖缺口与未接线检查。

用法：
  python tools/quality_audit_inventory.py --json
  python tools/quality_audit_inventory.py --json --output test_output/reports/quality_inventory.json
退出码：active 登记缺实现/测试为 1；仅有 planned/检出测试缺口为 0（债务可见，不冒充已修复）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.quality_check_catalog import catalog_summary, validate_catalog


def build_report() -> dict[str, Any]:
    summary = catalog_summary()
    problems = validate_catalog(ROOT)
    active = [item for item in summary["checks"] if item["status"] == "active"]
    summary["validation_problems"] = problems
    summary["efficacy_gaps"] = [
        item["id"] for item in active if not item["efficacy_tests"]
    ]
    summary["unwired_or_planned"] = [
        item["id"] for item in summary["checks"] if item["status"] == "planned"
    ]
    summary["aliases"] = [
        {"id": item["id"], "alias_of": item["alias_of"]}
        for item in summary["checks"] if item["status"] == "alias"
    ]
    summary["truthfulness_note"] = (
        "active+contract_tests 只证明登记/接线/结果契约；efficacy_tests 才表示"
        "已有已知好坏样本的检出能力。planned 不计入已执行或通过。"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="输出 JSON（默认仍是 JSON，保留兼容）")
    parser.add_argument("--output", type=Path, help="同时写入文件")
    args = parser.parse_args(argv)
    report = build_report()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"},
                     ensure_ascii=False, indent=2))
    return 1 if report["validation_problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
