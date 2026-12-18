"""从 chapter_NNN.json 恢复历史质检证据；不重新评分、不伪造解释。"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.chapter_persistence_subscriber import (
    annotations_from_quality,
    build_annotation_notes_md,
)
from core.project_layout import ProjectLayout
from core.quality_report_rendering import build_quality_report_md, quality_report_sections


def _load(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}

def _hash_status(recorded_hash: str, actual_hash: str) -> str:
    if not actual_hash:
        return "body_missing"
    if not recorded_hash:
        return "missing_recorded_hash"
    return "current" if recorded_hash == actual_hash else "changed"


def _report_status(hash_status: str) -> str:
    if hash_status == "current":
        return "current"
    if hash_status == "changed":
        return "stale"
    if hash_status == "missing_recorded_hash":
        return "unverifiable_missing_hash"
    return f"unverifiable_{hash_status}"


_CONTEXT_MISSING_PATTERNS = (
    "角色列表为空", "世界观设定为空", "伏笔列表为空", "成长轨迹数据缺失",
    "设定覆盖率偏低", "无法验证角色一致性", "无法验证世界观一致性", "无法验证伏笔回收",
)


def classify_legacy_context_issues(raw_issues: Any) -> dict[str, Any]:
    """把旧报告的空上下文/未启用资料与正文问题分开，原文完整保留。"""
    raw = [str(item) for item in raw_issues or [] if str(item).strip()]
    missing = [item for item in raw if any(pattern in item for pattern in _CONTEXT_MISSING_PATTERNS)]
    issues = [item for item in raw if item not in set(missing)]
    return {
        "issues": issues,
        "context_missing": missing,
        "context_missing_count": len(missing),
        "raw_issues": raw,
        "classification": "legacy_context_missing_separated_not_rescored",
    }


def _classified_quality(quality: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    classified = classify_legacy_context_issues(quality.get("issues"))
    recovered = dict(quality)
    recovered["issues"] = classified["issues"]
    recovered["raw_issues"] = classified["raw_issues"]
    recovered["context_missing"] = classified["context_missing"]
    recovered["context_missing_count"] = classified["context_missing_count"]
    recovered["unverified"] = [
        *[item for item in quality.get("unverified") or [] if isinstance(item, dict)],
        *[{"id": "legacy_context_missing", "check": "context_missing", "reason": item,
           "status": "not_evaluated"} for item in classified["context_missing"]],
    ]
    return recovered, classified


def _recovery_payload(
    record_path: Path, chapter_num: int, quality: dict[str, Any],
    annotations: list[Any], recorded_hash: str, actual_hash: str,
) -> dict[str, Any]:
    hash_status = _hash_status(recorded_hash, actual_hash)
    quality, classified = _classified_quality(quality)
    return {
        "_schema_version": "2.2.0",
        "_written_at": datetime.now().isoformat(),
        "_recovered_at": datetime.now().isoformat(),
        "_recovery_source": str(record_path),
        "chapter_num": chapter_num,
        "scores": quality,
        "annotations": annotations,
        "sections": quality_report_sections(quality),
        "source_hash": recorded_hash,
        "current_source_hash": actual_hash,
        "hash_status": hash_status,
        "report_status": _report_status(hash_status),
        "recovery_status": classified["classification"],
        "context_missing_count": classified["context_missing_count"],
        "literary_quality_verified": False,
    }


def _recovery_markdown(
    chapter_num: int, record: dict[str, Any], quality: dict[str, Any],
    annotations: list[Any], hash_status: str,
) -> str:
    title = str(record.get("title") or f"第{chapter_num}章")
    quality, _classified = _classified_quality(quality)
    markdown = build_quality_report_md(
        chapter_num, title, quality, annotations,
        inspected_at=str(record.get("_written_at") or ""),
    )
    markdown += (
        "\n\n> 历史证据恢复：仅把章节记录中已有的 issues/suggestions 同步到本报告，"
        "未重新评分，也未补造缺失维度；旧通过状态不等于当前正文或文学质量已验证。\n"
    )
    if hash_status == "changed":
        markdown += "> 正文 hash 不匹配，本报告已标 stale，不得为当前版本背书。\n"
    elif hash_status == "missing_recorded_hash":
        markdown += "> 旧记录未保存正文 hash，无法核验是否对应当前正文；报告状态为 unverifiable，不得视为当前版本通过。\n"
    elif hash_status == "body_missing":
        markdown += "> 当前正文缺失，无法核验历史报告对应版本；报告状态为 unverifiable_body_missing。\n"
    return markdown


def _write_recovered(
    layout: ProjectLayout, chapter_num: int, report_path: Path,
    markdown_path: Path, recovered: dict[str, Any], markdown: str,
    annotations: list[Any], written_at: str,
) -> dict[str, Any]:
    backup_root = Path("backup_files/latest_backup")
    backup_root.mkdir(parents=True, exist_ok=True)
    backup_dir = Path(tempfile.mkdtemp(prefix="quality_report_recovery_", dir=backup_root)) / f"第{chapter_num:03d}章"
    backup_dir.mkdir()
    for path in (report_path, markdown_path):
        if path.is_file():
            shutil.copy2(path, backup_dir / path.name)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(recovered, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(markdown, encoding="utf-8")
    annotation_path = Path(layout.chapter_annotation_path(chapter_num))
    preserved = annotation_path.is_file()
    if preserved:
        shutil.copy2(annotation_path, backup_dir / annotation_path.name)
    else:
        annotation_path.write_text(build_annotation_notes_md(
            chapter_num, annotations, written_at), encoding="utf-8")
    return {"annotations_preserved": preserved, "backup_dir": str(backup_dir)}


def _chapter_has_scores(record: dict[str, Any]) -> bool:
    quality = record.get("quality_scores")
    return isinstance(quality, dict) and bool(quality)


def _chapter_hash_state(record: dict[str, Any], content: str) -> tuple[str, str, bool]:
    actual_hash = hashlib.sha256(content.encode("utf-8")).hexdigest() if content else ""
    recorded_hash = str(record.get("content_hash") or "")
    return recorded_hash, actual_hash, bool(actual_hash and recorded_hash == actual_hash)


def recover_chapter(project: Path, chapter_num: int, *, write: bool = False) -> dict[str, Any]:
    layout = ProjectLayout(str(project))
    record_path = Path(layout.chapter_json_path(chapter_num))
    body_path = Path(layout.chapter_text_path(chapter_num))
    report_path = Path(layout.chapter_quality_json_path(chapter_num))
    markdown_path = Path(layout.chapter_quality_md_path(chapter_num))
    record = _load(record_path)
    raw_quality = record.get("quality_scores")
    quality: dict[str, Any] = raw_quality if isinstance(raw_quality, dict) else {}
    if not _chapter_has_scores(record):
        return {"chapter": chapter_num, "status": "no_quality_scores", "changed": False}
    content = body_path.read_text(encoding="utf-8") if body_path.is_file() else ""
    recorded_hash, actual_hash, hash_match = _chapter_hash_state(record, content)
    hash_status = _hash_status(recorded_hash, actual_hash)
    annotations = annotations_from_quality(quality, [])
    recovered = _recovery_payload(record_path, chapter_num, quality, annotations, recorded_hash, actual_hash)
    markdown = _recovery_markdown(chapter_num, record, quality, annotations, hash_status)
    result = {
        "chapter": chapter_num, "status": "recovered", "changed": True,
        "hash_match": hash_match, "hash_status": hash_status,
        "report_status": _report_status(hash_status),
        "issues": len(quality.get("issues") or []),
        "suggestions": len(quality.get("suggestions") or []), "report": recovered,
        "context_missing": len(recovered["scores"].get("context_missing") or []),
        "text_issues": len(recovered["scores"].get("issues") or []),
    }
    if write:
        result.update(_write_recovered(
            layout, chapter_num, report_path, markdown_path, recovered, markdown,
            annotations, str(record.get("_written_at") or "")))
    return result


def _chapter_numbers(project: Path, raw: str) -> list[int]:
    if raw.strip():
        items = [item.strip() for item in raw.split(",") if item.strip()]
        if not items or any(not item.isdigit() or int(item) < 1 for item in items):
            message = "章节号必须是逗号分隔的正整数"
            raise ValueError(message)
        return list(dict.fromkeys(int(item) for item in items))
    return sorted(int(path.stem.split("_")[-1])
                  for path in (project / "02_章节").glob("第*章/chapter_*.json"))


def _recover_selected(project: Path, number: int, write: bool) -> dict[str, Any]:
    if not Path(ProjectLayout(str(project)).chapter_json_path(number)).is_file():
        return {"chapter": number, "status": "chapter_record_missing", "changed": False}
    try:
        return recover_chapter(project, number, write=write)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"chapter": number, "status": "recovery_failed", "changed": False,
                "error": f"{type(exc).__name__}: {exc}"}


def _summary(project: Path, write: bool, results: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "project": str(project), "write": write,
        "recovered": sum(item["status"] == "recovered" for item in results),
        "missing": sum(item["status"] == "chapter_record_missing" for item in results),
        "failed": sum(item["status"] == "recovery_failed" for item in results),
        "stale": sum(item.get("report_status") == "stale" for item in results),
        "unverifiable": sum(str(item.get("report_status", "")).startswith("unverifiable_") for item in results),
        "results": [{key: value for key, value in item.items() if key != "report"} for item in results],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="恢复历史章节质检证据（不重新评分）")
    parser.add_argument("--project", required=True)
    parser.add_argument("--chapters", default="", help="逗号分隔章号；默认扫描全部 chapter_NNN.json")
    parser.add_argument("--write", action="store_true", help="实际备份并重建报告；默认只预览")
    args = parser.parse_args()
    project = Path(args.project)
    if not project.is_dir():
        parser.error(f"工程目录不存在或不是目录：{project}")
    try:
        chapters = _chapter_numbers(project, args.chapters)
    except ValueError as exc:
        parser.error(str(exc))
    if not chapters:
        parser.error("未找到可恢复的 chapter_NNN.json；请检查工程目录或用 --chapters 指定章号")
    results = [_recover_selected(project, number, args.write) for number in chapters]
    summary = _summary(project, args.write, results)
    output = Path("test_output/reports/quality_report_recovery_20261208.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "results"}, ensure_ascii=False))
    return 1 if summary["missing"] or summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
