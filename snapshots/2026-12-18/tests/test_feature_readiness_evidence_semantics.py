"""Feature readiness reports must not equate artifact presence with completion."""

from __future__ import annotations

from core.feature_completion_center import FeatureCompletionCenter


def test_artifact_presence_is_not_wiring_runtime_or_quality_verification(tmp_path):
    center = FeatureCompletionCenter(tmp_path)
    target = tmp_path / "core" / "web_research_report.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# web research report\n", encoding="utf-8")

    manifest = center.build_feature_readiness_manifest()
    item = next(row for row in manifest["features"] if row["key"] == "web_research")

    assert item["ready"] is True  # 旧字段保留：仅表示产物存在比例达到阈值
    assert item["artifact_ready"] is True
    assert item["wiring_verified"] is False
    assert item["runtime_verified"] is False
    assert item["quality_verified"] is False
    assert manifest["assessment_scope"] == "artifact_presence_only"
    assert manifest["functional_completion_verified"] is False
    assert manifest["literary_quality_verified"] is False

    report = center.run(auto_fix=False)
    assert report["summary"]["verified_feature_count"] == 0
    assert report["summary"]["artifact_ready_feature_count"] >= 1
    markdown = (
        tmp_path / "data" / "feature_completion" / "feature_completion_report.md"
    ).read_text(encoding="utf-8")
    assert "产物存在比例" in markdown
    assert "不代表功能已接线" in markdown
