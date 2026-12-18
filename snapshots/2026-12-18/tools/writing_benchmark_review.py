"""写作基准的匿名 A/B 评审与描述性评分汇总。"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

METRICS = ("want_next", "character_voice", "continuity", "naturalness")
SCHEMA_VERSION = 1


class ReviewUsageError(ValueError):
    """评审输入无效；由 writing_benchmark.UsageError 统一捕获。"""


def _read_json(path: str | Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"无法读取 JSON：{path}（{type(exc).__name__}）"
        raise ReviewUsageError(msg) from exc


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _now() -> str:
    from datetime import UTC, datetime
    return datetime.now(UTC).isoformat()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _artifact_path(project: Path, relative: str) -> Path:
    path = (project / relative).resolve()
    if not path.is_relative_to(project):
        msg = "artifact 路径越出项目目录"
        raise ReviewUsageError(msg)
    return path


def _result_project(result: dict[str, Any]) -> Path:
    value = result.get("project_dir") or result.get("config_summary", {}).get("project_dir")
    if not isinstance(value, str):
        msg = "result.json 缺少 project_dir"
        raise ReviewUsageError(msg)
    return Path(value)


def _review_artifacts(selected: dict[str, Any], project: Path) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    for change in selected.get("artifact_changes", []):
        if change.get("change_type") not in {"added", "modified"}:
            continue
        relative = change["path"]
        after = change.get("after") if isinstance(change.get("after"), dict) else {}
        artifacts.append({
            "absolute_path": str(_artifact_path(project, relative)),
            "root_relative_path": relative,
            "sha256": after.get("sha256"),
        })
    return artifacts


def _prepare_case_review(
    case_id: str, variants: dict[str, list[dict[str, Any]]], project: Path, seed: int,
    mappings: dict[str, dict[str, str]], round_map: dict[str, dict[str, int]],
) -> dict[str, Any] | None:
    successful = {variant: rounds for variant, rounds in variants.items() if rounds}
    if not successful:
        return None
    if len(variants) != 2 or len(successful) != 2:
        msg = f"case {case_id} 的成功 variant 不是两个 variant，暂不支持 A/B 盲评"
        raise ReviewUsageError(msg)
    labels = ["A", "B"]
    random.Random(f"{seed}:{case_id}").shuffle(labels)
    mapping = dict(zip(labels, sorted(successful), strict=True))
    mappings[case_id] = mapping
    round_map[case_id] = {}
    items: list[dict[str, Any]] = []
    for label in labels:
        selected = successful[mapping[label]][-1]
        round_map[case_id][label] = int(selected.get("repeat") or 0)
        selected_project = Path(selected.get("project_dir") or project)
        items.append({"label": label, "artifacts": _review_artifacts(selected, selected_project)})
    return {"case_id": case_id, "items": items}


def prepare_review(result_path: str | Path, *, seed: int = 0) -> tuple[dict[str, Any], dict[str, Any]]:
    result = _read_json(result_path)
    if not isinstance(result, dict) or not isinstance(result.get("rounds"), list):
        msg = "result.json 格式无效：缺少 rounds"
        raise ReviewUsageError(msg)
    project = _result_project(result)
    by_case: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for item in result["rounds"]:
        if not isinstance(item, dict):
            msg = "result.json rounds 项无效"
            raise ReviewUsageError(msg)
        by_case.setdefault(str(item["case_id"]), {}).setdefault(str(item["variant_id"]), [])
        if item.get("status") == "command_passed+artifact_changed":
            by_case[str(item["case_id"])][str(item["variant_id"])].append(item)
    mappings: dict[str, dict[str, str]] = {}
    round_map: dict[str, dict[str, int]] = {}
    review_cases: list[dict[str, Any]] = []
    for case_id, variants in by_case.items():
        case_review = _prepare_case_review(case_id, variants, project, seed, mappings, round_map)
        if case_review is not None:
            review_cases.append(case_review)
    if not review_cases:
        msg = "没有可评审的成功 case；A/B 盲评需要每个 case 两个成功 variant"
        raise ReviewUsageError(msg)
    directory = Path(result_path).resolve().parent
    review = {
        "schema_version": SCHEMA_VERSION, "created_at": _now(), "cases": review_cases,
        "literary_quality_verified": False, "human_review_status": "pending_ratings",
        "notice": "仅引用原产物路径，不复制正文；若原文件被覆盖，hash 是评审版本线索。",
    }
    blind_map = {
        "schema_version": SCHEMA_VERSION, "created_at": _now(), "seed": seed,
        "result_path": str(Path(result_path).resolve()), "mappings": mappings,
        "selected_rounds": round_map,
        "warning": "含匿名标签到 variant 的映射，评审完成前不要交给评审者。",
    }
    _write_json(directory / "review.json", review)
    _write_json(directory / "blind_map.json", blind_map)
    return review, blind_map


def _apply_score_values(scores: dict[str, Any], index: int, target: dict[str, list[int]]) -> None:
    for metric in METRICS:
        if metric not in scores:
            msg = f"ratings[{index}] 缺少指标 {metric}"
            raise ReviewUsageError(msg)
        value = scores[metric]
        if not _is_int(value) or not 1 <= value <= 5:
            msg = f"ratings[{index}].{metric} 必须是 1 到 5 的整数"
            raise ReviewUsageError(msg)
        target[metric].append(value)


def _apply_rating(
    record: Any, index: int, mappings: dict[str, Any], stats: dict[str, dict[str, Any]]
) -> tuple[str, str, str | None]:
    if not isinstance(record, dict):
        msg = f"ratings[{index}] 必须是对象"
        raise ReviewUsageError(msg)
    case_id, label = str(record.get("case_id", "")), str(record.get("label", ""))
    mapping = mappings.get(case_id)
    if not isinstance(mapping, dict) or label not in mapping:
        msg = f"未知 case 或盲标签：{case_id}/{label}"
        raise ReviewUsageError(msg)
    scores = record.get("scores")
    if not isinstance(scores, dict):
        msg = f"ratings[{index}] 缺少 scores 对象"
        raise ReviewUsageError(msg)
    selected_variant = str(mapping[label])
    _apply_score_values(scores, index, stats[selected_variant]["scores"])
    preference = record.get("preference")
    preference_variant = None
    if preference is not None:
        if preference not in mapping:
            msg = f"ratings[{index}].preference 是未知盲标签"
            raise ReviewUsageError(msg)
        preference_variant = str(mapping[preference])
    return case_id, label, preference_variant


def _rating_records(ratings_doc: Any, blind_map: Any) -> tuple[list[Any], dict[str, Any]]:
    raw_mappings = blind_map.get("mappings") if isinstance(blind_map, dict) else None
    mappings = raw_mappings if isinstance(raw_mappings, dict) else None
    if mappings is None:
        msg = "blind_map.json 缺少 mappings"
        raise ReviewUsageError(msg)
    records = ratings_doc.get("ratings") if isinstance(ratings_doc, dict) else ratings_doc
    if not isinstance(records, list) or not records:
        msg = "ratings 必须是非空数组或包含非空 ratings 数组"
        raise ReviewUsageError(msg)
    return records, mappings


def _rating_statistics(
    records: list[Any], mappings: dict[str, Any]
) -> tuple[dict[str, Any], set[tuple[str, str]], list[str]]:
    variant_ids = sorted({str(variant) for mapping in mappings.values() for variant in mapping.values()})
    stats: dict[str, dict[str, Any]] = {
        variant: {"scores": {metric: [] for metric in METRICS}, "preferences": 0}
        for variant in variant_ids
    }
    seen: set[tuple[str, str]] = set()
    for index, record in enumerate(records):
        case_id, label, preference_variant = _apply_rating(record, index, mappings, stats)
        if preference_variant is not None:
            stats[preference_variant]["preferences"] += 1
        seen.add((case_id, label))
    return stats, seen, variant_ids


def _variant_means(stats: dict[str, dict[str, Any]], variant_ids: list[str]) -> dict[str, Any]:
    variants: dict[str, Any] = {}
    for variant in variant_ids:
        values = stats[variant]["scores"]
        count = len(values[METRICS[0]])
        variants[variant] = {
            "sample_count": count,
            "means": {metric: round(sum(values[metric]) / count, 4) if count else None
                      for metric in METRICS},
            "preference_count": stats[variant]["preferences"],
        }
    return variants


def summarize_ratings(ratings_path: str | Path, blind_map_path: str | Path) -> dict[str, Any]:
    records, mappings = _rating_records(_read_json(ratings_path), _read_json(blind_map_path))
    stats, seen, variant_ids = _rating_statistics(records, mappings)
    return {
        "schema_version": SCHEMA_VERSION, "created_at": _now(),
        "sample_count": len(records), "rated_label_count": len(seen),
        "variants": _variant_means(stats, variant_ids), "literary_quality_verified": False,
        "human_review_status": "ratings_recorded",
        "significance_claimed": False, "inferential_statistics_performed": False,
        "note": "仅输出描述性均值与偏好计数；样本量有限，不得据此宣称统计显著或文学质量通过。",
    }
