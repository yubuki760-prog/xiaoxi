#!/usr/bin/env python3
"""只读 AC→实现/测试/证据追踪器；不执行文档中的命令，也不判定证据新鲜度。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

AC_RE = re.compile(r"AC-(\d+)", re.IGNORECASE)
DECL_RE = re.compile(
    r"^\s{0,3}(?P<heading>#{1,6}\s+)?(?:[-*+]\s+|\d+[.)]\s+)?"
    r"(?:\|\s*)?(?:\*\*|__)?\s*AC-(?P<num>\d+)(?:\*\*|__)?"
    r"\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+")
STATUS_RE = re.compile(
    r"\b(completed?|done|passed|in_progress|pending|blocked|failed)\b"
    r"|(已完成|进行中|待办|未完成|阻塞|失败)",
    re.IGNORECASE,
)
EVIDENCE_LABEL_RE = re.compile(r"evidence|证据|验证记录|验收记录", re.IGNORECASE)
TEST_LABEL_RE = re.compile(r"tests?|测试", re.IGNORECASE)
IMPL_LABEL_RE = re.compile(r"implementation|实现|改动文件", re.IGNORECASE)
PATH_RE = re.compile(
    r"(?<![\w./\\-])(?:tests?|tools|core|test_output|test-results|reports?|"
    r"code_fix_report|evidence|artifacts|docs|human_reference)/"
    r"[^\s`*<>|\"'，。；、（）【】]+",
    re.IGNORECASE,
)
BARE_RE = re.compile(
    r"(?<![\w./\\-])[A-Za-z0-9_][A-Za-z0-9_.-]*\."
    r"(?:jsonl?|log|md|txt|ya?ml|toml|ini|csv|html?|xml|png|jpe?g|zip)\b",
    re.IGNORECASE,
)
CODE_RE = re.compile(r"`([^`\n]+)`")
COMMAND_RE = re.compile(r"(?:\S*python(?:3)?(?:\.exe)?|py)\s+[^\n`]+", re.IGNORECASE)
EVIDENCE_EXTS = {
    ".json", ".jsonl", ".log", ".md", ".txt", ".yaml", ".yml", ".toml",
    ".csv", ".html", ".htm", ".xml", ".png", ".jpg", ".jpeg", ".zip",
}
EVIDENCE_PREFIXES = (
    "test_output/", "test-results/", "report/", "reports/", "code_fix_report/",
    "evidence/", "artifacts/",
)
KEYS = ("implementation", "tests", "evidence")
INVALID_ROOT_MESSAGE = "root 无效或缺少 .trae/specs: {root}"
UNKNOWN_TASK_MESSAGE = "未知 task: {tasks}"
SELF_TEST_PATH = "tests/test_ac_trace.py"


def _dedupe(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(v for v in values if v))


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig", errors="replace").splitlines()


def _clean_path(raw: str) -> str:
    value = raw.strip().strip("`\"'<>").replace("\\", "/")
    value = re.sub(r"::.*$", "", value)
    value = re.sub(r"[:#]\d+(?::\d+)?$", "", value)
    value = value.rstrip(".,;:!?)]}。，；：！？、）】")
    while value.startswith("./"):
        value = value[2:]
    return value


def _title(rest: str) -> str:
    value = rest.strip()
    value = re.sub(r"^[\s:：\-–—|]+", "", value)
    return value.replace("**", "").replace("__", "").strip()


def _summary(rest: str, lines: list[str]) -> str:
    title = _title(rest)
    if not title:
        for line in lines[1:]:
            candidate = _title(re.sub(r"^\s*(?:[-*+]\s+)?", "", line))
            if candidate:
                title = candidate
                break
    title = re.sub(r"\s+", " ", title) or "未命名验收项"
    return title if len(title) <= 120 else title[:120] + "..."


def _is_reference(rest: str) -> bool:
    return bool(re.match(r"^\s*(?:[、,，/]|和\b|and\b|～|~)", rest, re.IGNORECASE))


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


def _commands(lines: list[str]) -> list[str]:
    commands: list[str] = []
    for line in lines:
        commands.extend(
            code.strip()
            for code in CODE_RE.findall(line)
            if re.search(r"python(?:3)?(?:\.exe)?\b", code, re.IGNORECASE)
        )
        plain = CODE_RE.sub("", line)
        match = COMMAND_RE.search(plain)
        if match:
            commands.append(match.group(0).strip().rstrip("。；;，,"))
    return _dedupe(commands)


def _python_category(lower: str) -> str | None:
    if lower.startswith(("tests/", "test/")) and lower.endswith(".py"):
        return "tests"
    if lower.startswith(("core/", "tools/")) and lower.endswith(".py"):
        return "implementation"
    return None


def _is_evidence(path: str, lower: str, line: str, root: Path) -> bool:
    if lower.startswith(EVIDENCE_PREFIXES):
        return True
    return Path(lower).suffix in EVIDENCE_EXTS and (
        bool(EVIDENCE_LABEL_RE.search(line)) or "/" in lower or (root / path).exists()
    )


def _classify(raw: str, line: str, root: Path) -> str | None:
    path = _clean_path(raw)
    lower = path.lower()
    if not path or "://" in raw or lower.startswith((".runtime/", "python")):
        return None
    category = _python_category(lower)
    if category:
        return category
    if _is_evidence(path, lower, line, root):
        return "evidence"
    if TEST_LABEL_RE.search(line) and lower.endswith(".py"):
        return "tests"
    if IMPL_LABEL_RE.search(line) and lower.endswith(".py"):
        return "implementation"
    return None


def _heuristic_paths(lines: list[str], root: Path) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {key: [] for key in KEYS}
    for line in lines:
        candidates = PATH_RE.findall(line)
        for code in CODE_RE.findall(line):
            candidates.extend(BARE_RE.findall(code))
        if EVIDENCE_LABEL_RE.search(line):
            candidates.extend(BARE_RE.findall(line))
        for raw in candidates:
            category = _classify(raw, line, root)
            if category:
                found[category].append(_clean_path(raw))
    return {key: _dedupe(values) for key, values in found.items()}


def _evidence_block_start(lines: list[str], end: int) -> int | None:
    """返回紧邻 Evidence 小节标题的下标；不存在时返回 None。"""
    if end >= len(lines):
        return None
    index = end
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index >= len(lines) or not EVIDENCE_LABEL_RE.search(lines[index]):
        return None
    return index


def _evidence_block_ends(line: str, level: int) -> bool:
    if DECL_RE.match(line):
        return True
    heading = HEADING_RE.match(line)
    if heading and len(heading.group(1)) <= level:
        return True
    plain_paragraph = (
        line.strip()
        and not line[:1].isspace()
        and not line.lstrip().startswith(("-", "*", "+"))
    )
    return bool(plain_paragraph and not EVIDENCE_LABEL_RE.search(line))


def _adjacent_evidence(lines: list[str], end: int) -> list[str]:
    """只吸收紧邻的 Evidence/证据小节，避免把后续章节路径算入 AC。"""
    start = _evidence_block_start(lines, end)
    if start is None:
        return []
    heading = HEADING_RE.match(lines[start])
    level = len(heading.group(1)) if heading else 99
    result = [lines[start]]
    for line in lines[start + 1:]:
        if _evidence_block_ends(line, level):
            break
        result.append(line)
    return result


def _parse_spec(root: Path, task: str, spec_path: Path) -> list[dict]:
    text = spec_path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    explicit = _explicit_maps(text)
    starts: list[dict] = []
    current_heading_level = 0
    current: dict | None = None

    def finish(item: dict | None, end: int) -> None:
        if item is not None:
            item["end"] = end

    for index, line in enumerate(lines):
        heading = HEADING_RE.match(line)
        if heading:
            current_heading_level = len(heading.group(1))
        declaration = DECL_RE.match(line)
        if declaration and not _is_reference(declaration.group("rest")):
            finish(current, index)
            current = {
                "number": int(declaration.group("num")),
                "ac_id": f"AC-{declaration.group('num').zfill(2)}",
                "title": _summary(declaration.group("rest"), [line]),
                "start": index,
                "level": current_heading_level,
                "lines": [line],
            }
            starts.append(current)
        elif current is not None:
            if heading and current_heading_level <= current["level"]:
                finish(current, index)
                current = None
            else:
                current["lines"].append(line)
    finish(current, len(lines))

    items: list[dict] = []
    for ac in starts:
        block = ac["lines"]
        evidence_lines = _adjacent_evidence(lines, ac["end"])
        all_lines = block + evidence_lines
        number = ac["number"]
        paths = _heuristic_paths(all_lines, root)
        for key, values in explicit.get(number, {}).items():
            paths[key] = _dedupe(values)
        items.append({
            "task": task,
            "ac_id": ac["ac_id"],
            "_number": number,
            "_explicit_keys": set(explicit.get(number, {})),
            "summary": ac["title"],
            "implementation": paths["implementation"],
            "tests": paths["tests"],
            "evidence": paths["evidence"],
            "commands": _commands(all_lines),
            "status": None,
        })
    return items


def _task_sections(lines: list[str]) -> list[list[str]]:
    sections: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        heading = HEADING_RE.match(line)
        is_task = heading and (
            len(heading.group(1)) <= 2 or re.search(r"\bTask\b|任务", line, re.I)
        )
        if is_task and current:
            sections.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append(current)
    return sections


def _ac_numbers(line: str) -> set[int]:
    return {int(match.group(1)) for match in AC_RE.finditer(line)}


def _update_task_status(
    info: dict[int, dict], numbers: set[int], line: str, section_status: re.Match[str] | None,
) -> None:
    status = STATUS_RE.search(line) or section_status
    if not status:
        return
    for number in sorted(numbers):
        entry = info.setdefault(number, {"status": None, "lines": []})
        if entry["status"] is None:
            entry["status"] = status.group(0)


def _append_task_paths(info: dict[int, dict], numbers: set[int], line: str) -> None:
    if not (PATH_RE.search(line) or BARE_RE.search(line)):
        return
    for number in sorted(numbers):
        entry = info.setdefault(number, {"status": None, "lines": []})
        entry["lines"].append(line)


def _task_section_info(section: list[str]) -> dict[int, dict]:
    info: dict[int, dict] = {}
    status_line = next((line for line in section if re.search(r"status|状态", line, re.I)), "")
    section_status = STATUS_RE.search(status_line)
    numbered_lines = [(line, _ac_numbers(line)) for line in section]
    section_numbers = set().union(*(numbers for _, numbers in numbered_lines))
    for line, line_numbers in numbered_lines:
        if line_numbers:
            _update_task_status(info, line_numbers, line, section_status)
            _append_task_paths(info, line_numbers, line)
        elif section_numbers:
            _append_task_paths(info, section_numbers, line)
    return info


def _task_info(tasks_path: Path | None) -> dict[int, dict]:
    if tasks_path is None or not tasks_path.is_file():
        return {}
    info: dict[int, dict] = {}
    for section in _task_sections(_read_lines(tasks_path)):
        for number, details in _task_section_info(section).items():
            entry = info.setdefault(number, {"status": None, "lines": []})
            entry["lines"].extend(details["lines"])
            if entry["status"] is None:
                entry["status"] = details["status"]
    return info


def _test_mentions(root: Path) -> dict[int, list[str]]:
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return {}
    mentions: dict[int, list[str]] = {}
    for path in sorted(tests_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == SELF_TEST_PATH:
            # 本工具测试中的构造样例不是某个真实 AC 的测试提及。
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in AC_RE.finditer(text):
            mentions.setdefault(int(match.group(1)), []).append(rel)
    return mentions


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


def _select_task_dirs(specs_root: Path, selected: set[str]) -> list[Path]:
    task_dirs = sorted(path for path in specs_root.iterdir() if path.is_dir())
    if not selected:
        return task_dirs
    known = {path.name for path in task_dirs}
    unknown = sorted(selected - known)
    if unknown:
        raise ValueError(UNKNOWN_TASK_MESSAGE.format(tasks=", ".join(unknown)))
    return [path for path in task_dirs if path.name in selected]


def _enrich_item(
    item: dict, supplementary: dict, mentions: dict[int, list[str]],
    explicit_keys: set[str], root: Path,
) -> None:
    number = item.pop("_number")
    item.pop("_explicit_keys")
    item["status"] = supplementary.get("status")
    if supplementary.get("lines"):
        extra = _heuristic_paths(supplementary["lines"], root)
        for category in KEYS:
            if category not in explicit_keys:
                item[category] = _dedupe(item[category] + extra[category])
    if "tests" not in explicit_keys:
        item["tests"] = _dedupe(item["tests"] + mentions.get(number, []))
    _apply_existence(root, item)


def scan_root(root: str | Path, task_filter: Iterable[str] | None = None) -> dict:
    root = Path(root)
    specs_root = root / ".trae" / "specs"
    if not root.is_dir() or not specs_root.is_dir():
        raise ValueError(INVALID_ROOT_MESSAGE.format(root=root))
    selected = set(task_filter or [])
    task_dirs = _select_task_dirs(specs_root, selected)
    mentions = _test_mentions(root)
    tasks_report = []
    totals = {"tasks": 0, "acs": 0, "complete": 0, "incomplete": 0}
    for task_dir in task_dirs:
        spec_path = task_dir / "spec.md"
        acs = _parse_spec(root, task_dir.name, spec_path) if spec_path.is_file() else []
        info = _task_info(task_dir / "tasks.md")
        for item in acs:
            explicit_keys = item["_explicit_keys"]
            supplementary = info.get(item["_number"], {})
            _enrich_item(item, supplementary, mentions, explicit_keys, root)
        complete = sum(1 for item in acs if item["trace_complete"])
        tasks_report.append({
            "task": task_dir.name,
            "ac_count": len(acs),
            "complete": complete,
            "incomplete": len(acs) - complete,
            "acs": acs,
        })
        totals["tasks"] += 1
        totals["acs"] += len(acs)
        totals["complete"] += complete
        totals["incomplete"] += len(acs) - complete
    return {"tasks": tasks_report, "totals": totals}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="只读追踪 spec AC 的实现、测试与现存证据")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--task", action="append", default=[], help="任务目录名，可重复")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--strict", action="store_true")
    return parser


def _print_item(item: dict) -> None:
    print(f"{item['ac_id']} {item['summary']} [{item['evidence_state']}]")
    print(f"  implementation: {', '.join(item['implementation']) or '-'}")
    print(f"  tests: {', '.join(item['tests']) or '-'}")
    print(f"  evidence: {', '.join(item['evidence']) or '-'}")
    if item["missing"]:
        print(f"  missing: {', '.join(item['missing'])}")
    if item["stale_evidence"]:
        print(f"  stale evidence: {', '.join(item['stale_evidence'])}")


def _print_text_report(report: dict) -> None:
    for task in report["tasks"]:
        print(f"== {task['task']}: {task['complete']}/{task['ac_count']} complete ==")
        for item in task["acs"]:
            _print_item(item)
    totals = report["totals"]
    print(
        f"tasks={totals['tasks']} acs={totals['acs']} "
        f"complete={totals['complete']} incomplete={totals['incomplete']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        report = scan_root(args.root, args.task)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"ac-trace: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text_report(report)
    return 1 if args.strict and report["totals"]["incomplete"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
