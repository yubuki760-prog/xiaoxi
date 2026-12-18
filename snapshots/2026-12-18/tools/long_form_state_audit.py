#!/usr/bin/env python3
"""长篇工程只读状态审计：复用全书终审，补充确定性的文件与 JSON 检查。

默认不调用模型、不修改工程，也不调用会写入终审报告的 save_audit_reports。
只有显式传入 --output 时才写调用者指定的 JSON 报告。
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

RUNNER_KW = Callable[..., Any]
CHAPTER_DIR_RE = re.compile(r"第(\d+)章")
MANUSCRIPT_RE = re.compile(r"第(\d+)章\.md$")
ROOT_STATE_CANDIDATES = (
    ("project_state", "system/project_state.json"),
    ("timeline_state", "system/timeline.json"),
    ("character_states", "system/character_states.json"),
    ("foreshadow_state", "system/foreshadowing_state.json"),
    ("plan_manifest", "system/plan_manifest.json"),
    ("task_plan_state", "system/task_plan_state.json"),
    ("project_plan", "project_plan.json"),
    ("task_plan", "task_plan.json"),
)
UNVERIFIED_STATUSES = {"unverified", "partial"}


def default_audit_runner(project: Path, *, max_llm_calls: int) -> dict[str, Any]:
    """延迟导入重 core；真实复用 run_project_audit，不复制五类检测器。"""
    # core 的导入/组件提示可能写 stdout；CLI 的 --json 只允许报告本身占 stdout。
    with contextlib.redirect_stdout(sys.stderr):
        from core.book_final_audit import run_project_audit

        result = run_project_audit(project, max_llm_calls=max_llm_calls)
    if hasattr(result, "as_dict"):
        return dict(result.as_dict())
    if isinstance(result, dict):
        return dict(result)
    msg = "run_project_audit 返回了不支持的结果类型"
    raise TypeError(msg)


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _chapter_number(path: Path) -> int | None:
    match = CHAPTER_DIR_RE.fullmatch(path.name)
    return int(match.group(1)) if match else None


def _body_candidates(chapter_dir: Path, number: int) -> list[Path]:
    """与 project_layout.chapter_body_candidates 的三个既有权威名保持一致。"""
    return [
        chapter_dir / "正文.md",
        chapter_dir / f"第{number:03d}章.txt",
        chapter_dir / f"第{number}章.txt",
    ]


def _new_issue(number: int | None, reason: str, path: Path, root: Path) -> dict[str, Any]:
    return {"chapter": number, "reason": reason, "path": _relative(root, path)}


def _hash_body_file(
    root: Path, path: Path, number: int, role: str, state: dict[str, Any]
) -> None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        state["errors"].append({
            "code": "unreadable_chapter_file", "chapter": number,
            "path": _relative(root, path), "error": str(exc),
        })
        return
    state["chapter_files"].append({
        "chapter": number,
        "role": role,
        "path": _relative(root, path),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "hash_scope": "raw_file_bytes",
    })
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        state["errors"].append({
            "code": "invalid_utf8_body", "chapter": number,
            "path": _relative(root, path), "error": str(exc),
        })
        return
    if not text.strip():
        issue = _new_issue(number, "empty_body", path, root)
        state["missing_or_empty_body"].append(issue)
        state["errors"].append({"code": "empty_body", **issue})


def _check_chapter_group(
    root: Path, number: int, directories: list[Path], state: dict[str, Any]
) -> None:
    if len(directories) > 1:
        paths = [_relative(root, item) for item in directories]
        detail = {"chapter": number, "paths": paths}
        state["duplicate_chapter_numbers"].append(detail)
        state["errors"].append({"code": "duplicate_chapter_number", **detail})
    for directory in directories:
        existing = [item for item in _body_candidates(directory, number) if item.is_file()]
        if not existing:
            issue = _new_issue(number, "missing_body", directory, root)
            state["missing_or_empty_body"].append(issue)
            state["errors"].append({"code": "missing_body", **issue})
        for path in existing:
            _hash_body_file(root, path, number, "chapter_body", state)


def _check_manuscripts(root: Path, state: dict[str, Any]) -> dict[int, Path]:
    manuscripts: dict[int, Path] = {}
    manuscript_root = root / "04_正文"
    if not manuscript_root.is_dir():
        return manuscripts
    for path in sorted(manuscript_root.glob("第*章.md")):
        match = MANUSCRIPT_RE.fullmatch(path.name)
        if match and path.is_file():
            number = int(match.group(1))
            manuscripts[number] = path
            _hash_body_file(root, path, number, "manuscript_projection", state)
    return manuscripts


def _check_chapters(root: Path, state: dict[str, Any]) -> dict[int, list[Path]]:
    chapters_root = root / "02_章节"
    grouped: dict[int, list[Path]] = defaultdict(list)
    if chapters_root.is_dir():
        for directory in sorted(chapters_root.glob("第*章")):
            number = _chapter_number(directory)
            if number is not None and directory.is_dir():
                grouped[number].append(directory)

    for number, directories in sorted(grouped.items()):
        _check_chapter_group(root, number, directories, state)

    manuscripts = _check_manuscripts(root, state)

    state["discovered_chapter_numbers"] = sorted(set(grouped) | set(manuscripts))
    return grouped


def _check_json_file(
    root: Path, path: Path, kind: str, *, required: bool, state: dict[str, Any]
) -> None:
    entry: dict[str, Any] = {
        "kind": kind,
        "path": _relative(root, path),
        "required": required,
        "exists": path.is_file(),
        "json_parseable": None,
    }
    if not path.exists():
        entry["status"] = "absent_optional"
        state["state_files"].append(entry)
        return
    try:
        json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        entry["status"] = "invalid_or_unreadable"
        entry["json_parseable"] = False
        entry["error"] = str(exc)
        state["errors"].append({
            "code": "invalid_json" if isinstance(exc, json.JSONDecodeError) else "unreadable_json",
            "path": entry["path"], "error": str(exc),
        })
    else:
        entry["status"] = "parseable"
        entry["json_parseable"] = True
    state["state_files"].append(entry)


def _check_state_files(root: Path, state: dict[str, Any]) -> None:
    for kind, relative in ROOT_STATE_CANDIDATES:
        _check_json_file(root, root / relative, kind, required=False, state=state)

    chapters_root = root / "02_章节"
    if not chapters_root.is_dir():
        return
    for path in sorted(chapters_root.glob("第*章/system/state.json")):
        number = None
        if path.parent.parent.is_dir():
            number = _chapter_number(path.parent.parent)
        _check_json_file(root, path, "chapter_state", required=False, state=state)
        if number is not None:
            state["state_files"][-1]["chapter"] = number


def scan_project_state(project_dir: str | Path) -> dict[str, Any]:
    """只检查已存在文件，不要求旧工程具备任何特定 state/projection 文件。"""
    root = Path(project_dir)
    state: dict[str, Any] = {
        "state_ok": True,
        "errors": [],
        "chapter_files": [],
        "duplicate_chapter_numbers": [],
        "missing_or_empty_body": [],
        "state_files": [],
        "discovered_chapter_numbers": [],
        "scope": "仅文件存在性、正文非空、重复章号、原始字节 hash、JSON 可解析性、accepted/projection/04镜像 hash 对账与批注六件套存在性；不校验状态语义或正文内容一致性",
    }
    grouped = _check_chapters(root, state)
    before_numbers = set(state["discovered_chapter_numbers"])
    _check_state_files(root, state)

    # 已登记 state 但章目录/正文均不存在时，显式报缺失；仅有 04 镜像不算缺失。
    known_numbers = set(before_numbers)
    for entry in state["state_files"]:
        if entry["kind"] == "chapter_state" and entry.get("chapter") is not None:
            number = entry["chapter"]
            known_numbers.add(number)
            if number not in grouped and not (root / "04_正文" / f"第{number:03d}章.md").is_file():
                issue = _new_issue(number, "missing_body", root / "02_章节", root)
                state["missing_or_empty_body"].append(issue)
                state["errors"].append({"code": "missing_body", **issue})
    state["discovered_chapter_numbers"] = sorted(known_numbers)
    from tools.long_form_state_reconcile import reconcile_chapter_states

    state["errors"].extend(reconcile_chapter_states(root))
    state["failure_counts"] = dict(Counter(
        str(error.get("code") or "unknown") for error in state["errors"]
    ))
    state["state_ok"] = not state["errors"]
    return state


def _classify_check(name: str, raw: Any) -> tuple[str, dict[str, Any]]:
    check = raw if isinstance(raw, dict) else {}
    status = str(check.get("status") or ("executed" if check.get("checked", True) else "unverified"))
    item = {"check": name, "status": status, "checked": bool(check.get("checked", False))}
    for field in ("reason", "error"):
        if check.get(field):
            item[field] = check[field]
    if status == "skipped":
        item["required"] = check.get("required", True) is not False
    elif check.get("coverage_complete") is False:
        item["kind"] = "coverage_limited"
        item["reason"] = item.get("reason") or check.get("ledger_reason") or "coverage_incomplete"
    return status, item


def _classify_audit(
    audit: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    buckets: dict[str, list[dict[str, Any]]] = {
        "skipped": [], "failures": [], "unverified": [], "limitations": []
    }
    checks = audit.get("checks") if isinstance(audit.get("checks"), dict) else {}
    for name, raw in (checks or {}).items():
        status, item = _classify_check(name, raw)
        if status == "skipped":
            buckets["skipped"].append(item)
        elif status in {"failed", "error"}:
            buckets["failures"].append(item)
        elif status in UNVERIFIED_STATUSES or item["checked"] is False:
            buckets["unverified"].append(item)
        elif item.get("kind") == "coverage_limited":
            buckets["limitations"].append(item)
    failures = buckets["failures"]
    _append_audit_level_failures(audit, buckets)
    return buckets["skipped"], failures, buckets["unverified"], buckets["limitations"]


def _append_audit_level_failures(audit: dict[str, Any], buckets: dict[str, list[dict[str, Any]]]) -> None:
    failures = buckets["failures"]
    if audit.get("status") == "failed" and not any(x["check"] == "audit" for x in failures):
        failures.append({"check": "audit", "status": "failed", "error": audit.get("error", "audit_status_failed")})
    if audit.get("checked") is False and not failures and not buckets["unverified"] and not buckets["skipped"]:
        failures.append({"check": "audit", "status": "failed", "error": "audit_checked_false"})
    if audit.get("status") == "partial" and not any(buckets.values()):
        failures.append({"check": "audit", "status": "failed", "error": "partial_without_classified_check"})


def _run_audit(run: RUNNER_KW, root: Path, max_llm_calls: int) -> dict[str, Any]:
    audit: Any = run(root, max_llm_calls=max_llm_calls)
    if hasattr(audit, "as_dict"):
        audit = audit.as_dict()
    if not isinstance(audit, dict):
        msg = "audit runner must return a dict or AuditResult"
        raise TypeError(msg)
    return audit


def _audit_failure(exc: Exception) -> dict[str, Any]:
    return {
        "status": "failed", "checked": False, "checks": {}, "findings": [],
        "llm_calls": 0, "auto_rewrite": False, "error": str(exc),
    }


def _audit_gate_status(
    audit: dict[str, Any], skipped: list[dict[str, Any]],
    failures: list[dict[str, Any]], unverified: list[dict[str, Any]], allow_skipped: bool,
) -> tuple[bool, bool]:
    audit_ok = (
        audit.get("checked") is True
        and audit.get("status") not in {"failed", "partial"}
        and not skipped and not failures and not unverified
    )
    required_skipped = [item for item in skipped if item["required"]]
    gate_ok = not failures and not unverified and (not required_skipped or allow_skipped)
    return bool(audit_ok), gate_ok


def _audit_notes(skipped: list[dict[str, Any]], allow_skipped: bool) -> list[str]:
    notes = [
        "audit_ok 表示现有审计执行/覆盖状态，不等于文学质量无问题；findings 原样保留。",
        "chapter_files hash 为原始字节清单；accepted/projection/04镜像已做文本 hash 对账、"
        "批注六件套已查存在性；不证明正文语义一致。",
        "unverified 表示未覆盖项；本工具未独立执行真实模型或语义复核。",
    ]
    if allow_skipped and skipped:
        notes.append("已显式放行 skipped；放行 skipped 不等于质量通过，也不代表相关检查已执行。")
    return notes


def build_report(
    project_dir: str | Path,
    *,
    runner: RUNNER_KW | None = None,
    max_llm_calls: int = 0,
    allow_skipped: bool = False,
) -> dict[str, Any]:
    """聚合审计与额外检查；allow_skipped 只豁免 skipped，不豁免失败或 unverified。"""
    from tools.long_form_state_reconcile import (
        restore_audit_side_effects,
        snapshot_project_files,
    )

    root = Path(project_dir)
    # scan 必须先于 runner：真实审计链会把损坏 JSON 隔离改名，后扫会漏记 invalid_json（GI-20261217-011842）。
    before = snapshot_project_files(root)
    state = scan_project_state(root)
    try:
        audit = _run_audit(runner or default_audit_runner, root, max_llm_calls)
    except Exception as exc:  # noqa: BLE001 - 必须把运行异常转成失败报告和退出码 1
        audit = _audit_failure(exc)
    side_errors = restore_audit_side_effects(root, before)
    if side_errors:
        state["errors"].extend(side_errors)
        state["failure_counts"] = dict(Counter(
            str(error.get("code") or "unknown") for error in state["errors"]
        ))
        state["state_ok"] = not state["errors"]
    skipped, failures, unverified, limitations = _classify_audit(audit)
    audit_ok, audit_gate_ok = _audit_gate_status(
        audit, skipped, failures, unverified, allow_skipped
    )
    narrative_failures = list(failures)
    failures.extend({"check": "state", **error} for error in state["errors"])
    if allow_skipped:
        for item in skipped:
            item["waived_by_flag"] = True
    from tools.long_form_audit_report import assemble_report

    return assemble_report(
        root, max_llm_calls, allow_skipped, audit=audit, state=state,
        skipped=skipped, failures=failures, unverified=unverified,
        limitations=limitations, narrative_failures=narrative_failures,
        audit_ok=audit_ok, audit_gate_ok=audit_gate_ok,
        notes=_audit_notes(skipped, allow_skipped),
    )


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="长篇工程只读状态与终审审计")
    parser.add_argument("--project", help="工程目录")
    parser.add_argument("--json", action="store_true", help="stdout 输出完整 JSON")
    parser.add_argument("--output", type=Path, help="将完整 JSON 写入指定文件")
    parser.add_argument("--max-llm-calls", type=int, default=0, help="传给现有审计的 LLM 上限，默认 0")
    parser.add_argument("--allow-skipped", action="store_true", help="显式豁免 skipped；不等于质量通过")
    parser.add_argument("--emit-constraints", type=Path, help="写入 story_constraints.v1；只读审计，不改工程状态")
    parser.add_argument("--project-id", default="", help="约束中的可选项目标识，不写绝对路径")
    return parser.parse_args(argv)


def _emit_constraints(args: argparse.Namespace, report: dict[str, Any]) -> str:
    from core.story_constraints import build_constraints, validate_constraints

    constraints = build_constraints(report, project_id=args.project_id)
    problems = validate_constraints(constraints)
    if problems:
        return f"错误：约束契约校验失败：{problems}"
    path = args.emit_constraints
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(constraints, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        return f"错误：约束写入失败：{exc}"
    return ""


def _write_report_output(args: argparse.Namespace, payload: str) -> str:
    if not args.output:
        return ""
    try:
        args.output.write_text(payload + "\n", encoding="utf-8")
    except OSError as exc:
        return f"错误：报告写入失败：{exc}"
    return ""


def _validated_project(args: argparse.Namespace) -> tuple[Path | None, str]:
    if not args.project:
        return None, "错误：缺少 --project <工程目录>"
    root = Path(args.project)
    if not root.is_dir():
        return None, f"错误：工程目录不存在或不是目录：{root}"
    if args.max_llm_calls < 0:
        return None, "错误：--max-llm-calls 不能为负数"
    return root, ""


def _print_human_summary(report: dict[str, Any]) -> None:
    print(
        f"audit_ok={report['audit_ok']} state_ok={report['state_ok']} "
        f"skipped={len(report['skipped'])} failed={len(report['failures'])} "
        f"unverified={len(report['unverified']['checks'])} "
        f"limitations={len(report['limitations'])} exit={report['exit_code']}"
    )
    for note in report["notes"]:
        print(f"说明：{note}")
    for finding in report["audit"].get("findings") or []:
        print(f"发现：{finding}")


def main(argv: list[str] | None = None, *, runner: RUNNER_KW | None = None) -> int:
    args = _parse_args(argv)
    root, validation_error = _validated_project(args)
    if root is None:
        print(validation_error, file=sys.stderr)
        return 2
    report = build_report(
        root, runner=runner, max_llm_calls=args.max_llm_calls,
        allow_skipped=args.allow_skipped,
    )
    if args.emit_constraints:
        error = _emit_constraints(args, report)
        if error:
            print(error, file=sys.stderr)
            return 2
    payload = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    output_error = _write_report_output(args, payload)
    if output_error:
        print(output_error, file=sys.stderr)
        return 2
    if args.json:
        print(payload)
    else:
        _print_human_summary(report)
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
