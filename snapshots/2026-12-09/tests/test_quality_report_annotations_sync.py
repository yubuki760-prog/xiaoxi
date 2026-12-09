"""quality.issues/suggestions 必须同步到批注与报告，不得显示“无问题”。"""
from core.chapter_persistence_subscriber import (
    annotations_from_quality,
    build_quality_report_md,
)


def test_quality_issues_become_annotations_and_are_rendered():
    quality = {
        "overall_score": 73,
        "passed": True,
        "issues": ["主角给自己打电话，人物指代错误"],
        "suggestions": ["改为联系沈薇"],
    }
    annotations = annotations_from_quality(quality, [])
    assert any(item["type"] == "inconsistency" and "给自己打电话" in item["text"]
               for item in annotations)
    assert any("改为联系沈薇" in item["text"] for item in annotations)
    md = build_quality_report_md(6, "暗处", quality, annotations)
    assert "主角给自己打电话" in md
    assert "未发现重大问题" not in md
    assert "## 批注" in md
    annotation_section = md.split("## 批注", 1)[1].split("## 处置建议", 1)[0]
    assert "1. " in annotation_section
    assert "{'type'" not in annotation_section
    assert "\n1. \n" not in md


def test_existing_annotations_are_not_duplicated_or_discarded():
    existing = [{"type": "setting_hit", "text": "旧工牌"}]
    quality = {"issues": ["地点跳跃"]}
    annotations = annotations_from_quality(quality, existing)
    assert annotations[0] is existing[0]
    assert sum("地点跳跃" in str(item) for item in annotations) == 1
    assert len(annotations) == 2


def test_dict_issue_is_serialized_with_evidence():
    annotations = annotations_from_quality({
        "issues": [{"issue": "引号跨段错位", "snippet": "我不知道", "suggestion": "移回闭合符"}],
    }, [])
    text = " ".join(item["text"] for item in annotations)
    assert "引号跨段错位" in text and "我不知道" in text and "移回闭合符" in text
