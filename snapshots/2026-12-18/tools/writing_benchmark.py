"""真实写作 CLI 的 A/B 基准编排。
只记录命令、产物哈希和截断输出；命令成功不等于文学质量通过。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_review = importlib.import_module("tools.writing_benchmark_review")
ReviewUsageError = _review.ReviewUsageError
prepare_review = _review.prepare_review
summarize_ratings = _review.summarize_ratings

DEFAULT_OUTPUT_DIR = REPO_ROOT / "test_output" / "writing_benchmarks"
MAX_SUMMARY_CHARS = 2000
METRICS = ("want_next", "character_voice", "continuity", "naturalness")
SCHEMA_VERSION = 1
Executing = Callable[[list[str], Path, float], "ProcessOutcome"]

UsageError = ReviewUsageError

@dataclass
class ProcessOutcome:
    returncode: int | None
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False

def _now() -> str:
    return datetime.now(UTC).isoformat()

def _read_json(path: str | Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"无法读取 JSON：{path}（{type(exc).__name__}）"
        raise UsageError(msg) from exc

def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)

def _redact(value: Any, key: str = "") -> Any:
    if re.search(r"(?i)(api[_-]?key|secret|token|password|authorization)", key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k): _redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value

def _sanitize_args(args: list[str]) -> list[str]:
    cleaned: list[str] = []
    sensitive = re.compile(r"(?i)^--(api[_-]?key|secret|token|password|authorization)(=|$)")
    hide_next = False
    for arg in args:
        if hide_next:
            cleaned.append("[REDACTED]")
            hide_next = False
        elif sensitive.match(arg):
            cleaned.append(re.sub(r"(=).*$", r"\1[REDACTED]", arg))
            hide_next = "=" not in arg
        else:
            cleaned.append(arg)
    return cleaned

def _validate_args(value: Any, name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        msg = f"{name} 必须是字符串数组"
        raise UsageError(msg)
    return list(value)

def _validate_entries(value: Any, name: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value:
        msg = f"{name} 必须是非空数组"
        raise UsageError(msg)
    seen: set[str] = set()
    entries: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            msg = f"{name}[{index}] 必须是对象"
            raise UsageError(msg)
        entry_id = item.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip():
            msg = f"{name}[{index}].id 必须是非空字符串"
            raise UsageError(msg)
        if entry_id in seen:
            msg = f"{name} 存在重复 id：{entry_id}"
            raise UsageError(msg)
        seen.add(entry_id)
        entry = dict(item)
        entry["args"] = _validate_args(item.get("args", []), f"{name}[{index}].args")
        if name == "variants":
            _validate_variant_dirs(entry, index)
        entries.append(entry)
    return entries

def _resolve_variant_dir(value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    return path.resolve() if path.is_absolute() else (REPO_ROOT / path).resolve()


def _validate_variant_dirs(entry: dict[str, Any], index: int) -> None:
    for key in ("project_dir", "cwd"):
        value = entry.get(key)
        if value is None:
            continue
        resolved = _resolve_variant_dir(value)
        if resolved is None or not resolved.is_dir():
            msg = f"variants[{index}].{key} 必须是存在的目录"
            raise UsageError(msg)
        entry[key] = str(resolved)


def _config_project(raw: dict[str, Any]) -> Path:
    project_value = raw.get("project_dir")
    if not isinstance(project_value, str) or not project_value.strip():
        msg = "project_dir 必须是非空字符串"
        raise UsageError(msg)
    project_dir = Path(project_value).expanduser().resolve()
    if not project_dir.is_dir():
        msg = f"项目目录不存在或不是目录：{project_dir}"
        raise UsageError(msg)
    return project_dir


def _config_artifact_glob(raw: dict[str, Any]) -> str:
    pattern = raw.get("artifact_glob", "04_正文/**/*.txt")
    if not isinstance(pattern, str) or not pattern.strip():
        msg = "artifact_glob 必须是非空字符串"
        raise UsageError(msg)
    pattern = pattern.strip().replace("\\", "/")
    if Path(pattern).is_absolute() or ".." in Path(pattern).parts:
        msg = "artifact_glob 必须是项目目录内的相对模式"
        raise UsageError(msg)
    return pattern


def validate_config(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        msg = "配置顶层必须是 JSON 对象"
        raise UsageError(msg)
    project_dir = _config_project(raw)
    pattern = _config_artifact_glob(raw)
    cases = _validate_entries(raw.get("cases"), "cases")
    variants = _validate_entries(raw.get("variants"), "variants")
    for variant in variants:
        metadata = variant.get("metadata", {})
        if not isinstance(metadata, dict):
            msg = f"variant {variant['id']} 的 metadata 必须是对象"
            raise UsageError(msg)
    repeat = raw.get("repeat", 1)
    if not _is_int(repeat) or repeat < 1:
        msg = "repeat 必须是大于等于 1 的整数"
        raise UsageError(msg)
    timeout = raw.get("timeout_sec", 1800)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        msg = "timeout_sec 必须是数字"
        raise UsageError(msg)
    if not math.isfinite(timeout) or not 1 <= timeout <= 86400:
        msg = "timeout_sec 必须在 1 到 86400 秒之间"
        raise UsageError(msg)
    return {**raw, "project_dir": str(project_dir), "artifact_glob": pattern,
            "cases": cases, "variants": variants, "repeat": repeat, "timeout_sec": timeout}

def load_config(path: str | Path) -> dict[str, Any]:
    return validate_config(_read_json(path))

def _artifact_path(project: Path, relative: str) -> Path:
    path = (project / relative).resolve()
    if not path.is_relative_to(project):
        msg = "artifact 路径越出项目目录"
        raise UsageError(msg)
    return path

def _snapshot(project: Path, pattern: str) -> list[dict[str, Any]]:
    root = project.resolve()
    items: list[dict[str, Any]] = []
    for path in project.glob(pattern):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            msg = "artifact 符号链接越出项目目录"
            raise UsageError(msg)
        digest = hashlib.sha256()
        with resolved.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        items.append({"path": resolved.relative_to(root).as_posix(),
                       "size": resolved.stat().st_size, "sha256": digest.hexdigest()})
    return sorted(items, key=lambda item: item["path"])

def _diff(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> list[dict[str, Any]]:
    old = {item["path"]: item for item in before}
    new = {item["path"]: item for item in after}
    changes: list[dict[str, Any]] = []
    for path in sorted(old.keys() | new.keys()):
        if path not in old:
            changes.append({"path": path, "change_type": "added", "after": new[path]})
        elif path not in new:
            changes.append({"path": path, "change_type": "removed", "before": old[path]})
        elif old[path] != new[path]:
            changes.append({"path": path, "change_type": "modified",
                            "before": old[path], "after": new[path]})
    return changes

def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)

def _summary(value: Any) -> tuple[str, bool]:
    text = _text(value)
    keys = r"api[_-]?key|secret|token|password|authorization"
    text = re.sub(rf"(?i)((?:{keys})\s*[\"']?\s*[:=]\s*)([\"']).*?\2",
                  r"\1\2[REDACTED]\2", text)
    text = re.sub(rf"(?i)\b({keys})\s*[:=]\s*[^\s,;]+", r"\1=[REDACTED]", text)
    return text[:MAX_SUMMARY_CHARS], len(text) > MAX_SUMMARY_CHARS

def _json_status(stdout: str) -> tuple[bool | None, bool]:
    candidates = _json_ok_candidates(stdout)
    if not candidates:
        return None, False
    cli_like = [item for item in candidates if "status" in item and "data" in item]
    chosen = cli_like[-1] if cli_like else candidates[-1]
    return chosen["ok"], True


def _json_ok_candidates(stdout: str) -> list[dict[str, Any]]:
    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    index = 0
    while index < len(stdout):
        start = stdout.find("{", index)
        if start < 0:
            break
        try:
            value, end = decoder.raw_decode(stdout[start:])
        except json.JSONDecodeError:
            index = start + 1
            continue
        if isinstance(value, dict) and isinstance(value.get("ok"), bool):
            candidates.append(value)
        # 跳过整个已解析对象，避免把 data 内的历史 ok 当成顶层结果。
        index = start + max(end, 1)
    return candidates

def run_subprocess(argv: list[str], cwd: Path, timeout_sec: float) -> ProcessOutcome:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        if not argv or Path(argv[0]).resolve() != Path(sys.executable).resolve() or argv[1:3] != ["-m", "core.writing_cli"]:
            msg = "基准只允许当前 Python 解释器执行 core.writing_cli"
            raise ValueError(msg)
        completed = subprocess.run(  # nosec B603 - 固定解释器与 CLI 模块，参数数组传递且 shell=False
            argv, cwd=cwd, env=env, timeout=timeout_sec, shell=False,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
        return ProcessOutcome(completed.returncode, completed.stdout or "",
                              completed.stderr or "", False)
    except subprocess.TimeoutExpired as exc:
        return ProcessOutcome(None, _text(exc.stdout), _text(exc.stderr), True)

def _outcome(value: Any) -> ProcessOutcome:
    if isinstance(value, ProcessOutcome):
        return value
    if isinstance(value, subprocess.CompletedProcess):
        return ProcessOutcome(value.returncode, _text(value.stdout), _text(value.stderr), False)
    if isinstance(value, dict):
        return ProcessOutcome(value.get("returncode", value.get("exit_code")),
                              _text(value.get("stdout")), _text(value.get("stderr")),
                              bool(value.get("timed_out", False)))
    if isinstance(value, tuple) and len(value) == 3:
        return ProcessOutcome(value[0], _text(value[1]), _text(value[2]), False)
    return ProcessOutcome(getattr(value, "returncode", None),
                          _text(getattr(value, "stdout", "")),
                          _text(getattr(value, "stderr", "")),
                          bool(getattr(value, "timed_out", False)))

def _run_executor(
    executor: Executing, argv: list[str], cwd: Path, timeout_sec: float,
    failure_reasons: list[str],
) -> ProcessOutcome:
    try:
        return _outcome(executor(argv, cwd, timeout_sec))
    except subprocess.TimeoutExpired as exc:
        return ProcessOutcome(None, _text(exc.stdout), _text(exc.stderr), True)
    except (TimeoutError, OSError) as exc:
        failure_reasons.append("executor_error")
        return ProcessOutcome(None, "", f"执行器错误：{type(exc).__name__}: {exc}", False)


def _collect_failures(
    outcome: ProcessOutcome, json_ok: bool | None, generated: list[dict[str, Any]],
    changes: list[dict[str, Any]], failure_reasons: list[str],
) -> None:
    if outcome.timed_out:
        failure_reasons.append("timeout")
    elif outcome.returncode != 0:
        failure_reasons.append("nonzero_exit")
    if json_ok is False:
        failure_reasons.append("json_ok_false")
    if not generated:
        failure_reasons.append("no_artifact_change")
        if changes:
            failure_reasons.append("only_removed_artifact")


def _execute_one(config: dict[str, Any], case: dict[str, Any], variant: dict[str, Any],
                 repeat_index: int, executor: Executing) -> dict[str, Any]:
    project = Path(variant.get("project_dir") or config["project_dir"])
    working_dir = Path(variant.get("cwd") or REPO_ROOT)
    before = _snapshot(project, config["artifact_glob"])
    argv = [sys.executable, "-m", "core.writing_cli", *variant["args"], *case["args"],
            "--project", str(project)]
    started = time.monotonic()
    started_at = _now()
    failure_reasons: list[str] = []
    outcome = _run_executor(
        executor, argv, working_dir, config["timeout_sec"], failure_reasons
    )
    duration = round(time.monotonic() - started, 3)
    after = _snapshot(project, config["artifact_glob"])
    changes = _diff(before, after)
    generated = [change for change in changes if change["change_type"] in {"added", "modified"}]
    stdout, stdout_truncated = _summary(outcome.stdout)
    stderr, stderr_truncated = _summary(outcome.stderr)
    json_ok, json_parsed = _json_status(outcome.stdout)
    command_passed = outcome.returncode == 0 and not outcome.timed_out and json_ok is not False
    _collect_failures(outcome, json_ok, generated, changes, failure_reasons)
    artifact_changed = bool(generated)
    status = "command_passed+artifact_changed" if command_passed and artifact_changed and not failure_reasons else "failed"
    return {
        "case_id": case["id"], "variant_id": variant["id"], "repeat": repeat_index,
        "project_dir": str(project), "cwd": str(working_dir),
        "started_at": started_at, "duration_sec": duration, "exit_code": outcome.returncode,
        "timed_out": outcome.timed_out, "command_passed": command_passed,
        "json_parsed": json_parsed, "ok": json_ok,
        "artifact_changed": artifact_changed, "status": status,
        "failure_reasons": failure_reasons, "artifacts_before": before,
        "artifacts_after": after, "artifact_changes": changes,
        "stdout_summary": stdout, "stdout_truncated": stdout_truncated,
        "stderr_summary": stderr, "stderr_truncated": stderr_truncated,
        "stdout_max_chars": MAX_SUMMARY_CHARS,
    }

def _comparison_mode(rounds: list[dict[str, Any]]) -> str:
    environments = {
        json.dumps({key: item.get(key) for key in ("project_dir", "cwd")}, sort_keys=True)
        for item in rounds
    }
    return "distinct_variant_environments" if len(environments) > 1 else "same_environment_repeat"


def run_benchmark(config: dict[str, Any], output_dir: str | Path | None = None,
                  *, executor: Executing | None = None) -> dict[str, Any]:
    config = validate_config(config)
    executor = executor or run_subprocess
    started_at = _now()
    rounds: list[dict[str, Any]] = []
    rounds.extend(
        _execute_one(config, case, variant, repeat_index, executor)
        for case in config["cases"]
        for variant in config["variants"]
        for repeat_index in range(1, config["repeat"] + 1)
    )
    passed = sum(item["status"] == "command_passed+artifact_changed" for item in rounds)
    failed = len(rounds) - passed
    comparison_mode = _comparison_mode(rounds)
    report = {
        "schema_version": SCHEMA_VERSION,
        "started_at": started_at, "finished_at": _now(),
        "project_dir": config["project_dir"], "artifact_glob": config["artifact_glob"],
        "config_summary": _redact({
            "project_dir": config["project_dir"], "artifact_glob": config["artifact_glob"],
            "cases": [{"id": item["id"], "args": _sanitize_args(item["args"])}
                      for item in config["cases"]],
            "variants": [{"id": item["id"], "args": _sanitize_args(item["args"]),
                          "metadata": item.get("metadata", {})}
                         for item in config["variants"]],
            "repeat": config["repeat"], "timeout_sec": config["timeout_sec"],
        }),
        "variants": [{"id": item["id"], "metadata": _redact(item.get("metadata", {}))}
                     for item in config["variants"]],
        "rounds": rounds,
        "comparison_mode": comparison_mode,
        "summary": {"total": len(rounds), "passed": passed, "failed": failed},
        "literary_quality_verified": False,
        "human_review_status": "not_provided",
        "interpretation": "仅验证命令退出码、JSON ok 与产物哈希变化；不代表文学质量合格。",
        "output_notice": {"summaries_truncated_to_chars": MAX_SUMMARY_CHARS,
                          "may_contain_manuscript": True, "full_stdout_stderr_saved": False},
    }
    destination = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR
    _write_json(destination / "result.json", report)
    return report

def exit_code(report: dict[str, Any]) -> int:
    return 1 if report.get("summary", {}).get("failed", 0) else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="writing_benchmark")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="运行真实 CLI 基准")
    run.add_argument("--config", required=True)
    run.add_argument("--output-dir", default=None)
    prepare = sub.add_parser("prepare-review", help="生成匿名 A/B 评审文件")
    prepare.add_argument("--result", required=True)
    prepare.add_argument("--seed", type=int, default=0)
    summary = sub.add_parser("summarize-review", help="汇总人工评分")
    summary.add_argument("--ratings", required=True)
    summary.add_argument("--blind-map", required=True)
    summary.add_argument("--output", default=None)
    return parser

def main(argv: list[str] | None = None, *, executor: Executing | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    try:
        if args.command == "run":
            report = run_benchmark(load_config(args.config), args.output_dir, executor=executor)
            print(json.dumps(report["summary"], ensure_ascii=False))
            return exit_code(report)
        if args.command == "prepare-review":
            prepare_review(args.result, seed=args.seed)
            print("已生成 review.json 与 blind_map.json；盲映射需单独保管。")
            return 0
        summary = summarize_ratings(args.ratings, args.blind_map)
        rendered = json.dumps(summary, ensure_ascii=False, indent=2)
        if args.output:
            _write_json(Path(args.output), summary)
        print(rendered)
        return 0
    except UsageError as exc:
        print(f"用法错误：{exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
