"""实际控制器反馈入口必须带上章界修正，不能只在另一组装器生效。"""
from core.chapter_rewrite_feedback_composer import compose_rewrite_feedback


def test_arc_feedback_composer_includes_specific_boundary_rollback():
    inspection = {"issues": [
        "章纲越界：提前兑现或破坏第2章核心事件：林默在登记簿发现流水号冲突；"
        "后续依赖：第2章据此展开调查；原文：流水号不对。",
    ]}
    feedback = compose_rewrite_feedback(inspection, extractor=lambda _i, _s: "原批语")
    assert "【章界修正·必须改剧情结果】" in feedback
    assert "流水号冲突" in feedback
    assert "尚未取得登记簿或比对结论" in feedback
