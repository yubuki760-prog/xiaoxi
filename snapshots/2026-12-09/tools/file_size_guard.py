#!/usr/bin/env python3
"""源码文件体积守卫：新文件限大、存量大文件冻结增长、普通文件限额增长。

设计目标：
- 不把历史大文件一次性判红；
- 历史大文件只能缩小，不能继续增长；
- 新文件从诞生起受阈值约束；
- 特殊生成数据/巨型入口必须在豁免文件写明原因、负责人和到期复核日。

基线 JSON 只记录每个文件的行数与内容哈希，不包含可随时调高的阈值。
阈值与豁免规则见 code_quality.toml 的 [file_size_guard]。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from file_size_baseline_ops import normalize_selected_paths, parse_renames

try:
    import tomllib as tomli
except ModuleNotFoundError:  # pragma: no cover - 兼容 3.10
    import tomli  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "code_quality.toml"
DEFAULT_BASELINE = ROOT / "code_fix_report" / "file_size_baseline.json"
DEFAULT_BASELINE_DIR = ROOT / "code_fix_report" / "file_size_baseline.d"
DEFAULT_REPORT = ROOT / "code_fix_report" / "file_size_guard_report.json"
DEFAULT_EXEMPTIONS = ROOT / "code_fix_report" / "file_size_exemptions.json"


@dataclass(frozen=True)
class Settings:
    max_new_lines: int
    large_file_threshold: int
    max_growth_lines: int
    targets: tuple[str, ...]
    exclude_parts: tuple[str, ...]
    exclude_globs: tuple[str, ...]


@dataclass(frozen=True)
class Violation:
    code: str
    file: str
    message: str
    lines: int
    limit: int

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "file": self.file, "message": self.message,
                "lines": self.lines, "limit": self.limit}


def load_settings(config_path: Path = DEFAULT_CONFIG) -> Settings:
    data = tomli.loads(config_path.read_text(encoding="utf-8"))
    raw = data.get("file_size_guard", {})
    return Settings(
        max_new_lines=int(raw.get("max_new_lines", 1200)),
        large_file_threshold=int(raw.get("large_file_threshold", 1800)),
        max_growth_lines=int(raw.get("max_growth_lines", 100)),
        targets=tuple(raw.get("targets", ["core", "launcher", "tools", "plugins", "shared"])),
        exclude_parts=tuple(raw.get("exclude_parts", [])),
        exclude_globs=tuple(raw.get("exclude_globs", [])),
    )


def line_count(path: Path) -> int:
    # splitlines 与编辑器/Python 统计口径一致；末尾换行不额外产生空行。
    return len(path.read_text(encoding="utf-8-sig", errors="replace").splitlines())


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _excluded(rel: str, settings: Settings) -> bool:
    path = Path(rel)
    if any(part in settings.exclude_parts for part in path.parts):
        return True
    return any(path.match(pattern) for pattern in settings.exclude_globs)


def _candidate_files(root: Path, target: str) -> list[Path]:
    base = root / target
    if any(char in target for char in "*?["):
        return [path for path in root.glob(target)
                if path.is_file() and path.suffix == ".py"]
    if base.is_file() and base.suffix == ".py":
        return [base]
    if base.is_dir():
        return list(base.rglob("*.py"))
    return []


def iter_source_files(root: Path, settings: Settings) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for target in settings.targets:
        for path in _candidate_files(root, target):
            rel = path.relative_to(root).as_posix()
            if not _excluded(rel, settings):
                files[rel] = path
    return dict(sorted(files.items()))


def load_exemptions(path: Path = DEFAULT_EXEMPTIONS) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("exemptions", data if isinstance(data, list) else [])
    result = {}
    for entry in entries:
        if isinstance(entry, dict) and entry.get("file"):
            result[str(entry["file"])] = entry
    return result


def validate_exemption(entry: dict[str, Any], today: date | None = None) -> str | None:
    required = ("reason", "owner", "expires")
    missing = [key for key in required if not str(entry.get(key) or "").strip()]
    if missing:
        return f"豁免缺少字段: {','.join(missing)}"
    try:
        expires = date.fromisoformat(str(entry["expires"]))
    except ValueError:
        return "expires 必须为 YYYY-MM-DD"
    if expires < (today or date.today()):
        return f"豁免已于 {expires.isoformat()} 到期"
    return None


def _new_file_violation(rel: str, lines: int, settings: Settings,
                        registering: bool, bootstrapping: bool) -> list[Violation]:
    if bootstrapping:
        return []
    if lines > settings.max_new_lines:
        message = (f"新文件 {lines} 行 > {settings.max_new_lines}；"
                   "按职责拆分，或登记有到期日的豁免")
        return [Violation("NEW_FILE_TOO_LARGE", rel, message, lines, settings.max_new_lines)]
    if not registering:
        message = (f"新文件 {lines} 行尚未登记体积基线；显式运行 --update-baseline 登记，"
                   "禁止隐形绕过增长棘轮")
        return [Violation("NEW_FILE_UNBASELINED", rel, message, lines, settings.max_new_lines)]
    return []


def _growth_violation(rel: str, lines: int, old: dict[str, Any], settings: Settings) -> list[Violation]:
    old_lines = int(old.get("lines", 0))
    if old.get("exempt_new") and lines > settings.max_new_lines:
        message = ("该文件曾凭豁免作为新巨型文件登记；现在 "
                   f"{lines} 行仍超新文件限额，必须续期豁免或拆分，不能转为普通存量文件")
        return [Violation("EXEMPTION_REQUIRED", rel, message, lines, settings.max_new_lines)]
    if old_lines > settings.large_file_threshold:
        if lines > old_lines:
            message = (f"存量大文件 {old_lines}→{lines}（+{lines-old_lines}）；"
                       "只允许缩小，禁止继续膨胀")
            return [Violation("LEGACY_FILE_GREW", rel, message, lines, old_lines)]
    elif lines - old_lines > settings.max_growth_lines:
        growth = lines - old_lines
        message = (f"较基线增长 {growth} 行 > {settings.max_growth_lines}"
                   f"（{old_lines}→{lines}）；新增职责请拆模块")
        return [Violation("FILE_GROWTH_EXCEEDED", rel, message, lines,
                          old_lines + settings.max_growth_lines)]
    return []


def collect_violations(
    current: dict[str, int],
    baseline: dict[str, Any],
    settings: Settings,
    exemptions: dict[str, dict[str, Any]] | None = None,
    today: date | None = None,
    *,
    registering: bool = False,
    bootstrapping: bool = False,
) -> list[Violation]:
    exemptions = exemptions or {}
    old_files = baseline.get("files", {})
    violations: list[Violation] = []
    for rel, lines in sorted(current.items()):
        old = old_files.get(rel)
        exemption = exemptions.get(rel)
        if exemption:
            problem = validate_exemption(exemption, today)
            if problem:
                violations.append(Violation("EXEMPTION_INVALID", rel, problem, lines, 0))
            continue
        if old is None:
            violations.extend(_new_file_violation(rel, lines, settings, registering, bootstrapping))
        else:
            violations.extend(_growth_violation(rel, lines, old, settings))
    return violations


def make_baseline(files: dict[str, Path]) -> dict[str, Any]:
    from file_size_baseline_ops import make_baseline as impl

    return impl(files)


def merge_baseline(*args: Any, **kwargs: Any) -> tuple[dict[str, Any], list[str]]:
    from file_size_baseline_ops import merge_baseline as impl

    return impl(*args, **kwargs)


def _rename_sources(*args: Any, **kwargs: Any) -> dict[str, str]:
    from file_size_baseline_ops import rename_sources

    return rename_sources(*args, **kwargs)


def _selected_changes(*args: Any, **kwargs: Any) -> dict[str, Any]:
    from file_size_baseline_ops import selected_changes

    return selected_changes(*args, **kwargs)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _resolve_baseline_dir(baseline_path: Path, explicit: str | None) -> Path:
    if explicit is not None:
        return Path(explicit).resolve()
    if baseline_path.resolve() == DEFAULT_BASELINE.resolve():
        return DEFAULT_BASELINE_DIR.resolve()
    return baseline_path.parent / "file_size_baseline.d"


def _baseline_dir(args: argparse.Namespace, baseline_path: Path) -> Path:
    return _resolve_baseline_dir(baseline_path, getattr(args, "baseline_dir", None))


def _load_baseline(args: argparse.Namespace, baseline_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    from baseline_shard_store import ShardError, load_shards

    directory = _baseline_dir(args, baseline_path)
    if directory.exists():
        try:
            _metadata, entries = load_shards(directory)
        except ShardError as exc:
            raise ValueError(str(exc)) from exc
        return {"schema_version": 2, "files": entries}, entries
    if baseline_path.exists():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        return baseline, baseline.get("files", {})
    return {"files": {}}, {}


def write_baseline(args: argparse.Namespace, baseline_path: Path, baseline: dict[str, Any]) -> None:
    from baseline_shard_store import write_shards

    directory = _baseline_dir(args, baseline_path)
    if directory.exists() or getattr(args, "sharded", False):
        write_shards(directory, baseline.get("files", {}), kind="file_size")
    else:
        write_json(baseline_path, baseline)


def _violation_result(violations: list[Violation], selected_paths: set[str]) -> int:
    blocking = [item for item in violations if not selected_paths or item.file in selected_paths]
    warned = [item for item in violations if item not in blocking]
    for item in warned:
        print(f"[SELECTED-ONLY-WARN] {item.file}: {item.message}", file=sys.stderr)
    if not blocking:
        return 0
    for item in blocking:
        print(f"[{item.code}] {item.file}: {item.message}", file=sys.stderr)
    print(f"FILE-SIZE-GUARD-FAIL {len(blocking)} violations", file=sys.stderr)
    return 1


def _update_selected_or_full(*args: Any, **kwargs: Any) -> tuple[int, int]:
    from file_size_baseline_ops import update_selected_or_full

    return update_selected_or_full(*args, **kwargs)


def _print_update_result(file_count: int, preserved_count: int,
                         baseline_dir: Path, baseline_path: Path) -> None:
    suffix = f"; preserved growth zero-point for {preserved_count} existing files" if preserved_count else ""
    destination = baseline_dir if baseline_dir.exists() else baseline_path
    print(f"FILE-SIZE-BASELINE-UPDATED {file_count} files{suffix} -> {destination}")


def _write_run_report(args: argparse.Namespace, files: dict[str, Path],
                      baseline: dict[str, Any], violations: list[Violation],
                      settings: Settings) -> None:
    report = {
        "ok": not violations,
        "files_scanned": len(files),
        "baseline_files": len(baseline.get("files", {})),
        "violations": [item.as_dict() for item in violations],
        "settings": {
            "max_new_lines": settings.max_new_lines,
            "large_file_threshold": settings.large_file_threshold,
            "max_growth_lines": settings.max_growth_lines,
        },
    }
    write_json(Path(args.report).resolve(), report)


def _apply_rename_baseline(args: argparse.Namespace, old_files: dict[str, Any],
                           files: dict[str, Path], baseline: dict[str, Any]) -> int | None:
    try:
        renames = parse_renames(getattr(args, "rename", []) or [])
        _rename_sources(renames, old_files, files)
    except ValueError as exc:
        print(f"FILE-SIZE-RENAME-REJECTED: {exc}", file=sys.stderr)
        return 2
    # 只把显式 rename 映射交给合并阶段；不能提前写入 baseline["files"]，
    # 否则旧文件集合会把新路径误判为“已登记”并拒绝合法搬家。
    return None


def _selected_paths_or_exit(args: argparse.Namespace, files: dict[str, Path],
                            old_files: dict[str, Any]) -> tuple[set[str], int | None]:
    raw_selected = getattr(args, "paths", []) or []
    try:
        return normalize_selected_paths(raw_selected, set(files) | set(old_files)), None
    except ValueError as exc:
        print(f"FILE-SIZE-PATH-REJECTED: {exc}", file=sys.stderr)
        return set(), 2


def run(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    config_path = Path(args.config).resolve()
    settings = load_settings(config_path)
    files = iter_source_files(root, settings)
    counts = {rel: line_count(path) for rel, path in files.items()}
    baseline_path = Path(args.baseline).resolve()
    baseline_dir = _baseline_dir(args, baseline_path)
    bootstrapping = not baseline_path.exists() and not baseline_dir.exists()
    if bootstrapping and not args.update_baseline:
        print(f"FILE-SIZE-BASELINE-MISSING {baseline_path} 或 {baseline_dir}; 先运行 --update-baseline", file=sys.stderr)
        return 2
    baseline, old_files = _load_baseline(args, baseline_path)
    baseline = {"schema_version": baseline.get("schema_version", 1), "files": old_files}
    rename_exit = _apply_rename_baseline(args, old_files, files, baseline)
    if rename_exit is not None:
        return rename_exit
    exemptions = load_exemptions(Path(args.exemptions).resolve())
    violations = collect_violations(
        counts, baseline, settings, exemptions,
        registering=args.update_baseline, bootstrapping=bootstrapping,
    )
    _write_run_report(args, files, baseline, violations, settings)
    selected_paths, path_exit = _selected_paths_or_exit(args, files, old_files)
    if path_exit is not None:
        return path_exit
    violation_exit = _violation_result(violations, selected_paths)
    if violation_exit:
        return violation_exit
    if args.update_baseline:
        try:
            file_count, preserved_count = _update_selected_or_full(
                args, baseline_path, baseline_dir, baseline, files, settings, exemptions, old_files,
            )
        except ValueError as exc:
            print(f"FILE-SIZE-BASELINE-REJECTED: {exc}", file=sys.stderr)
            return 2
        _print_update_result(file_count, preserved_count, baseline_dir, baseline_path)
        return 0
    print(f"FILE-SIZE-GUARD-OK {len(files)} files; 0 violations")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT), help="项目根目录")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="code_quality.toml")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE), help="旧单文件体积基线 JSON（兼容注入）")
    parser.add_argument("--baseline-dir", default=None, help="分片基线目录；缺省按 --baseline 路径派生，正式路径使用 code_fix_report/file_size_baseline.d")
    parser.add_argument("--paths", nargs="*", default=[], help="定向检查/更新的项目相对路径；只写所属分片")
    parser.add_argument("--rename", action="append", default=[], metavar="新路径=旧路径",
                        help="显式声明文件搬家并继承旧行数零点；可重复")
    parser.add_argument("--remove", action="append", default=[],
                        help="定向更新时显式删除已消失的旧基线条目；可重复")
    parser.add_argument("--sharded", action="store_true", help="更新时写分片目录")
    parser.add_argument("--exemptions", default=str(DEFAULT_EXEMPTIONS), help="豁免 JSON")
    parser.add_argument("--report", default=str(DEFAULT_REPORT), help="检查报告 JSON")
    parser.add_argument("--update-baseline", action="store_true", help="显式重建当前体积基线；不得用于掩盖增长")
    return parser


if __name__ == "__main__":
    raise SystemExit(run(build_parser().parse_args()))
