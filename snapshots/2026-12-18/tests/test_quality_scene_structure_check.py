"""场景结构确定性检查进入统一评分 envelope 的回归。"""


def test_scene_structure_check_runs_before_registered_coverage():
    from core.quality_scene_structure_check import apply_chapter_check_envelope

    content = (
        "她决定查清录音里的名字，这是她今晚必须完成的目标。"
        "门外的人突然推门而入，双方在狭窄走廊里争夺录音笔。"
        "她最终保留了备份，却发现来人拿走的只是诱饵。"
    )
    inspection = {"scores": {}, "checks": {}, "issues": [], "suggestions": []}
    result = apply_chapter_check_envelope(inspection, content, 1)
    scene = result["checks"]["scene_structure"]
    assert scene["evaluation_status"] == "evaluated"
    assert scene["source"] == "deterministic_scene_structure"
    assert scene["score"] is not None
    assert "scene_structure" in result["scores"]
    assert "scene_structure" not in result["unverifiable_checks"]


def test_scene_structure_failure_is_explicit_unevaluated(monkeypatch):
    from core.quality_scene_structure_check import apply_chapter_check_envelope
    import core.narrative_structure_engine as narrative

    def boom():
        raise RuntimeError("analyzer unavailable")

    monkeypatch.setattr(narrative, "get_scene_structure_analyzer", boom)
    inspection = {"scores": {}, "checks": {}, "issues": [], "suggestions": []}
    result = apply_chapter_check_envelope(inspection, "正文", 1)
    scene = result["checks"]["scene_structure"]
    assert scene["evaluation_status"] == "error"
    assert scene["not_evaluated"] is True
    assert "analyzer unavailable" in scene["reason"]
    assert "scene_structure" in result["unverifiable_checks"]
