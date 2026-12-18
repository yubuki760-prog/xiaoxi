"""P345：确定性文本信号对坏 genre/tags/manifest 行必须安全降级。"""

import json

from core.prose_text_signals import analyze_manifest, analyze_text, narrative_pov_from_plan

CONTRAST = "那不是恐惧，而是排斥。不是死亡，而是删除。不是熄灭，而是失联。"


def test_non_string_genre_and_bad_tags_container_do_not_kill_analysis():
    result = analyze_text(CONTRAST, genre=None)
    assert result["status"] in {"ok", "partial"}
    assert result["genre"] == ""
    assert any(s["signal_type"] == "contrast_cluster" for s in result["signals"])

    bad_tags = analyze_text(CONTRAST, genre="都市", paragraph_tags=["not", "a", "mapping"])
    assert bad_tags["status"] == "partial"
    assert "ignored_invalid_paragraph_tags_container" in bad_tags["warnings"]
    assert any(s["signal_type"] == "contrast_cluster" for s in bad_tags["signals"])


def test_invalid_tag_rows_and_values_are_skipped_without_crashing():
    result = analyze_text(
        CONTRAST + "\n\n他抬起头。她转过身。",
        genre="都市",
        paragraph_tags={"bad": None, 0: 123, 1: ["core_setting"], 2: "humor"},
    )
    assert result["status"] == "partial"
    assert "ignored_invalid_paragraph_tag_index" in result["warnings"]
    assert result["paragraphs"][0]["exempted"] is False
    assert result["paragraphs"][1]["exempted"] is True


def test_narrative_pov_from_non_mapping_plan_returns_empty():
    assert narrative_pov_from_plan(None) == ""
    assert narrative_pov_from_plan([]) == ""
    assert narrative_pov_from_plan({"project_dir": None}) == ""


def test_manifest_bad_sample_rows_are_isolated_and_valid_sample_still_analyzed(tmp_path):
    chapter = tmp_path / "ch001.txt"
    chapter.write_text("他抬起头。她转过身。", encoding="utf-8")
    manifest = tmp_path / "samples.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "samples": [
                    None,
                    {"id": "missing-path"},
                    {"id": "valid", "path": "ch001.txt", "genre": "都市"},
                ],
            }
        ),
        encoding="utf-8",
    )
    result = analyze_manifest(manifest)
    assert len(result["samples"]) == 3
    assert result["samples"][0]["status"] == "unavailable"
    assert result["samples"][0]["unavailable_reason"] == "invalid_sample_row"
    assert result["samples"][1]["status"] == "unavailable"
    assert result["samples"][1]["unavailable_reason"] == "invalid_sample_path"
    assert result["samples"][2]["id"] == "valid"
    assert result["samples"][2]["status"] in {"ok", "partial"}


def test_manifest_non_list_samples_container_is_explicit_unavailable(tmp_path):
    manifest = tmp_path / "samples.json"
    manifest.write_text(json.dumps({"schema_version": 1, "samples": None}), encoding="utf-8")
    result = analyze_manifest(manifest)
    assert result["samples"] == []
    assert "invalid_samples_container" in result["manifest_warnings"]
