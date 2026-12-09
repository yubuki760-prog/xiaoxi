"""历史质检报告只读重放：能解释则还原证据，不能则明确 legacy 不可解释。

不重跑 LLM、不修改原报告、不补造扣分。分数公式缺原始维度/审计轨迹时，
只列出报告中真实存在的 issues/checks，并把 score_explicability 标为
legacy_score_unexplained（或 partially_explained）。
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

from core.quality_envelope import normalize_quality_envelope


def replay_report(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    artifact = raw.get("scores") if isinstance(raw.get("scores"), dict) else raw
    envelope = normalize_quality_envelope(artifact)
    checks = artifact.get("checks") if isinstance(artifact.get("checks"), dict) else {}
    nested_scores = artifact.get("scores") if isinstance(artifact.get("scores"), dict) else {}
    score_audit = artifact.get("score_audit")
    has_dimensions = isinstance(artifact.get("dimension_scores"), dict)
    explicability = _score_explicability(score_audit, has_dimensions, checks, nested_scores)
    check_evidence = _check_evidence(checks)
    return {
        "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name,
        "chapter": raw.get("chapter_num") or artifact.get("chapter_num"),
        "schema": envelope["schema"],
        "old_score": envelope["overall_score"],
        "old_passed": envelope["passed"],
        "old_quality_status": envelope["quality_status"],
        "coverage": envelope["coverage"],
        "score_basis": envelope["score_basis"],
        "score_explicability": explicability,
        "score_audit": score_audit,
        "reported_issues": envelope["issues"],
        "reported_suggestions": artifact.get("suggestions") or [],
        "reported_dimension_scores": nested_scores,
        "check_evidence": check_evidence,
        "limitations": [
            "历史报告未保存基础 10 维原始分数与权重计算轨迹，不能从总分反推真实扣分。",
            "checks/issues 仅证明报告记录了这些发现，不证明其检测正确，也不得补造未记录的 deduction。",
        ] if explicability != "replayable_envelope" else [],
        "read_only": True,
    }


def _score_explicability(score_audit: Any, has_dimensions: bool,
                         checks: dict[str, Any], nested_scores: dict[str, Any]) -> str:
    if score_audit and has_dimensions:
        return "replayable_envelope"
    if checks and nested_scores:
        return "partially_explained"
    return "legacy_score_unexplained"


def _check_evidence(checks: dict[str, Any]) -> dict[str, Any]:
    return {
        name: {
            "passed": check.get("passed"),
            "score": check.get("score"),
            "issue": check.get("issue") or "",
            "is_exception": bool(check.get("is_exception") or check.get("is_timeout")),
        }
        for name, check in checks.items() if isinstance(check, dict)
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    items = [replay_report(path) for path in args.reports]
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"reports": items}, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    for item in items:
        print(f"chapter={item['chapter']} score={item['old_score']} "
              f"status={item['old_quality_status']} explicability={item['score_explicability']} "
              f"issues={len(item['reported_issues'])}")
    print(f"WROTE {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
