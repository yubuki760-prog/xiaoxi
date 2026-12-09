"""质检分数校准：好坏样本、混淆矩阵、题材分层与校准等级。

样本 manifest：
{
  "samples": [
    {"id":"...", "text":"正文或路径", "text_path":"可选", "label":"good|bad",
     "genre":"科幻", "source":"authorized_corpus|human_rated|synthetic_smoke|legacy_report",
     "license":"授权/来源说明", "human_reviewed": true,
     "quality": {"overall_score": 82, "coverage": 1.0}}
  ]
}
默认只读；quality 缺失时可用 --score-command 外接重放命令，本工具不伪造分数。
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, NoReturn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VALID_LABELS = {"good", "bad"}
VALID_SOURCES = {"authorized_corpus", "human_rated", "synthetic_smoke", "legacy_report"}


@dataclass(frozen=True)
class CalibrationSample:
    sample_id: str
    label: str
    genre: str
    source: str
    text: str = ""
    score: float | None = None
    human_reviewed: bool = False
    license_note: str = ""
    coverage: float | None = None


def _invalid(message: str) -> NoReturn:
    raise ValueError(message)


def _required_text(item: dict[str, Any], key: str, sample_id: str) -> str:
    value = str(item.get(key) or "")
    if not value:
        _invalid(f"{sample_id}: 缺 {key}")
    return value


def _quality_dict(item: dict[str, Any]) -> dict[str, Any]:
    quality = item.get("quality")
    return quality if isinstance(quality, dict) else {}


def _sample_score(item: dict[str, Any]) -> float | None:
    raw = item.get("score", _quality_dict(item).get("overall_score"))
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    return None


def _sample_coverage(item: dict[str, Any]) -> float | None:
    raw = _quality_dict(item).get("coverage", item.get("coverage"))
    return float(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else None


def _validate_sample(item: dict[str, Any], sample_id: str) -> tuple[str, str]:
    if item.get("label") not in VALID_LABELS:
        _invalid(f"{sample_id}: label 必须为 good/bad")
    source = _required_text(item, "source", sample_id)
    if source not in VALID_SOURCES:
        _invalid(f"{sample_id}: source 非法")
    license_note = str(item.get("license") or item.get("license_note") or "")
    if not license_note:
        _invalid(f"{sample_id}: 缺 source/license 授权说明")
    return source, license_note


def _sample_from_item(item: Any, index: int) -> CalibrationSample:
    if not isinstance(item, dict):
        _invalid(f"samples[{index}] 必须是对象")
    sample_id = _required_text(item, "id", f"samples[{index}]")
    source, license_note = _validate_sample(item, sample_id)
    text = str(item.get("text") or "")
    if not text and item.get("text_path"):
        text = Path(str(item["text_path"])).read_text(encoding="utf-8-sig")
    return CalibrationSample(
        sample_id=sample_id, label=str(item["label"]),
        genre=str(item.get("genre") or "未分类"), source=source,
        text=text, score=_sample_score(item),
        human_reviewed=bool(item.get("human_reviewed", False)),
        license_note=license_note, coverage=_sample_coverage(item),
    )


def load_sample_manifest(path: Path) -> list[CalibrationSample]:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    items = raw.get("samples") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        _invalid("manifest 必须包含 samples 数组")
    result: list[CalibrationSample] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        sample = _sample_from_item(item, index)
        if sample.sample_id in seen:
            _invalid(f"重复样本 id: {sample.sample_id}")
        seen.add(sample.sample_id)
        result.append(sample)
    return result


def _empty_matrix() -> dict[str, int]:
    return {"tp": 0, "tn": 0, "fp": 0, "fn": 0}


def _matrix(samples: list[CalibrationSample], threshold: float) -> dict[str, int]:
    matrix = _empty_matrix()
    for sample in samples:
        if sample.score is None:
            continue
        predicted_good = sample.score >= threshold
        if sample.label == "good" and predicted_good:
            matrix["tp"] += 1
        elif sample.label == "bad" and not predicted_good:
            matrix["tn"] += 1
        elif sample.label == "good":
            matrix["fn"] += 1
        else:
            matrix["fp"] += 1
    return matrix


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _meets_grade3(
    *, authorized_samples: int, genres: int, good_count: int, bad_count: int,
    minimum_bad_recall: float, maximum_good_false_pass: float,
) -> bool:
    return (
        authorized_samples >= 30 and genres >= 3
        and good_count >= 10 and bad_count >= 10
        and minimum_bad_recall >= 0.75 and maximum_good_false_pass <= 0.15
    )


def calibration_grade(
    *, authorized_samples: int, genres: int, human_reviewed: bool,
    good_count: int, bad_count: int, minimum_bad_recall: float,
    maximum_good_false_pass: float,
) -> int:
    """0 无有效授权样本；1 有 smoke；2 有标注但不足；3 达到初步校准门槛。"""
    if authorized_samples <= 0:
        return 0
    if not (human_reviewed and good_count and bad_count):
        return 1
    if _meets_grade3(
        authorized_samples=authorized_samples, genres=genres,
        good_count=good_count, bad_count=bad_count,
        minimum_bad_recall=minimum_bad_recall,
        maximum_good_false_pass=maximum_good_false_pass,
    ):
        return 3
    return 2


def _label_scores(samples: list[CalibrationSample], label: str) -> list[float]:
    return [item.score for item in samples if item.label == label and item.score is not None]


def _genre_metrics(samples: list[CalibrationSample], threshold: float) -> dict[str, Any]:
    by_genre: dict[str, Any] = {}
    for genre in sorted({item.genre for item in samples}):
        subset = [item for item in samples if item.genre == genre]
        matrix = _matrix(subset, threshold)
        by_genre[genre] = {
            "samples": len(subset), "scored": sum(item.score is not None for item in subset),
            "confusion_matrix": matrix,
            "bad_recall": _ratio(matrix["tn"], matrix["tn"] + matrix["fp"]),
            "good_false_reject": _ratio(matrix["fn"], matrix["tp"] + matrix["fn"]),
        }
    return by_genre


def _limitations(grade: int, samples: list[CalibrationSample]) -> list[str]:
    limitations: list[str] = []
    if grade < 3:
        limitations.append(
            "未达到等级3：需至少30个授权/人工评审样本、3个题材、good/bad各10，"
            "且 bad_recall≥0.75、good_false_reject≤0.15；当前不得宣称出版级校准。"
        )
    if any(item.source == "synthetic_smoke" for item in samples):
        limitations.append("synthetic_smoke 仅验证工具/检测器行为，不能代表真实读者或出版质量。")
    if any(item.coverage is not None and item.coverage < 0.70 for item in samples):
        limitations.append("部分样本评分覆盖率<70%，其分数不能用于证明区分度。")
    return limitations


def _authorized_grade(samples: list[CalibrationSample], matrix: dict[str, int]) -> int:
    authorized = [item for item in samples if item.source in {"authorized_corpus", "human_rated"}]
    reviewed = all(item.human_reviewed for item in authorized) and bool(authorized)
    bad_recall = _ratio(matrix["tn"], matrix["tn"] + matrix["fp"]) or 0.0
    good_false_pass = _ratio(matrix["fn"], matrix["tp"] + matrix["fn"]) or 1.0
    return calibration_grade(
        authorized_samples=len(authorized),
        genres=len({item.genre for item in authorized}), human_reviewed=reviewed,
        good_count=sum(item.label == "good" for item in authorized),
        bad_count=sum(item.label == "bad" for item in authorized),
        minimum_bad_recall=bad_recall, maximum_good_false_pass=good_false_pass,
    )


def evaluate_samples(samples: list[CalibrationSample], *, threshold: float = 70.0) -> dict[str, Any]:
    scored = [item for item in samples if item.score is not None]
    matrix = _matrix(scored, threshold)
    good_scores = _label_scores(scored, "good")
    bad_scores = _label_scores(scored, "bad")
    good_mean = round(statistics.fmean(good_scores), 2) if good_scores else None
    bad_mean = round(statistics.fmean(bad_scores), 2) if bad_scores else None
    bad_recall = _ratio(matrix["tn"], matrix["tn"] + matrix["fp"])
    good_false_pass = _ratio(matrix["fn"], matrix["tp"] + matrix["fn"])
    grade = _authorized_grade(samples, matrix)
    return {
        "sample_count": len(samples), "scored": len(scored),
        "unscored": len(samples) - len(scored),
        "threshold": threshold, "confusion_matrix": matrix,
        "good_mean_score": good_mean, "bad_mean_score": bad_mean,
        "separation": {"score_gap": round(good_mean - bad_mean, 2)
                       if good_mean is not None and bad_mean is not None else None},
        "metrics": {
            "bad_recall": bad_recall,
            "good_false_reject": good_false_pass,
            "accuracy": _ratio(matrix["tp"] + matrix["tn"], sum(matrix.values())),
            "coverage": _ratio(len(scored), len(samples)),
        },
        "genres": _genre_metrics(samples, threshold),
        "calibration_grade": grade,
        "publication_calibrated": False,
        "limitations": _limitations(grade, samples),
        "samples": [asdict(item) for item in samples],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=70.0)
    args = parser.parse_args(argv)
    samples = load_sample_manifest(args.manifest)
    report = evaluate_samples(samples, threshold=args.threshold)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {key: value for key, value in report.items() if key not in {"samples", "genres"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"WROTE {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
