"""WP-COVER：长章分块并集覆盖全文，失败块不得静默通过。"""
from __future__ import annotations

from core.quality_context_assembler import merge_chunk_results, split_content_for_inspection


def test_chunks_cover_5000_8000_12000_chars_with_overlap():
    for length in (5000, 8000, 12000):
        content = "段" * 200 + "\n\n" + "甲" * length
        chunks = split_content_for_inspection(content, chunk_chars=2400, overlap=120)
        assert len(chunks) >= 2 if length > 5000 else len(chunks) >= 1
        assert chunks[0].start == 0
        assert chunks[-1].end == len(content)
        for left, right in zip(chunks, chunks[1:]):
            assert right.start < left.end
        covered = []
        for chunk in chunks:
            covered.extend(range(chunk.start, chunk.end))
        assert len(covered) >= len(content)
        assert {index for chunk in chunks for index in range(chunk.start, chunk.end)} == set(range(len(content)))


def test_conflict_at_6000_is_in_later_chunk_and_merged():
    marker = "尾部明确事实冲突：主角已在北城，却同时出现在南城。"
    content = "甲" * 5800 + marker + "乙" * 1800
    chunks = split_content_for_inspection(content, chunk_chars=2400, overlap=120)
    hit = [chunk for chunk in chunks if chunk.start <= 5800 < chunk.end]
    assert hit, "6000 字附近的冲突必须落入实际检查块"

    results = []
    for chunk in chunks:
        if chunk.start <= 5800 < chunk.end:
            results.append({
                "passed": False, "score": 35, "issue": "尾部事实冲突",
                "evidence": [{"char_start": 5800, "char_end": 5800 + len(marker)}],
            })
        else:
            results.append({"passed": True, "score": 100, "issue": "", "suggestion": ""})
    merged = merge_chunk_results(results, chunks, len(content))
    assert merged["passed"] is False
    assert merged["score"] == 35
    assert merged["coverage"]["status"] == "complete"
    assert merged["coverage"]["total_chars"] == len(content)
    assert merged["coverage"]["examined_ranges"]
    assert merged["coverage"]["failed_chunks"] == []


def test_not_applicable_none_score_chunks_do_not_compare_or_create_failure():
    chunks = split_content_for_inspection("甲" * 7000, chunk_chars=2400, overlap=100)
    results = [{
        "passed": False, "score": None, "issue": "",
        "not_evaluated": True, "not_applicable": True,
        "evaluation_status": "not_evaluated",
        "suggestion": "当前项目无可验证战力规则，本项未评估",
    } for _ in chunks]

    merged = merge_chunk_results(results, chunks, 7000)

    assert merged["passed"] is True
    assert merged["score"] is None
    assert merged["not_evaluated"]
    assert merged["issues"] == []
    assert merged["coverage"]["failed_chunks"] == []


def test_numeric_failure_still_wins_when_other_chunks_are_not_applicable():
    chunks = split_content_for_inspection("甲" * 5000, chunk_chars=2400, overlap=100)
    results = []
    for index, _chunk in enumerate(chunks):
        if index == 0:
            results.append({"passed": False, "score": 35, "issue": "事实冲突"})
        else:
            results.append({"passed": False, "score": None, "not_applicable": True})

    merged = merge_chunk_results(results, chunks, 5000)

    assert merged["passed"] is False
    assert merged["score"] == 35
    assert merged["issues"] == ["事实冲突"]


def test_failed_chunk_marks_partial_not_full_pass():
    chunks = split_content_for_inspection("甲" * 7000, chunk_chars=2400, overlap=100)
    results = [{"passed": True, "score": 100} for _ in chunks]
    results[1] = {"passed": False, "score": 40, "issue": "检查超时", "is_timeout": True}

    merged = merge_chunk_results(results, chunks, 7000)

    assert merged["coverage"]["status"] == "partial"
    assert merged["coverage"]["failed_chunks"] == [chunks[1].index]
    assert merged["not_evaluated"]
    assert merged["passed"] is True, "超时属于未评估，不得伪装成正文不合格，也不得显示全文通过"
    assert merged["fully_evaluated"] is False


def _scene_inspection():
    return {"scores": {}, "checks": {}, "issues": [], "suggestions": []}


def test_scene_structure_check_runs_before_registered_coverage():
    from core.quality_scene_structure_check import apply_chapter_check_envelope

    content = (
        "她决定查清录音里的名字，这是她今晚必须完成的目标。"
        "门外的人突然推门而入，双方在狭窄走廊里争夺录音笔。"
        "她最终保留了备份，却发现来人拿走的只是诱饵。"
    )
    result = apply_chapter_check_envelope(_scene_inspection(), content, 1)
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
    result = apply_chapter_check_envelope(_scene_inspection(), "正文", 1)
    scene = result["checks"]["scene_structure"]
    assert scene["evaluation_status"] == "error"
    assert scene["not_evaluated"] is True
    assert "analyzer unavailable" in scene["reason"]
    assert "scene_structure" in result["unverifiable_checks"]


def test_real_score_pipeline_wires_scene_structure(monkeypatch):
    from core.quality_inspector import QualityInspector
    import core.quality_inspection_runtime as runtime
    import core.quality_check_envelope as envelope

    monkeypatch.setattr(runtime, "run_comprehensive_analysis", lambda *a, **k: None)
    monkeypatch.setattr(envelope, "apply_comprehensive_envelope", lambda data: data)
    inspector = object.__new__(QualityInspector)
    inspector._log = lambda *a, **k: None
    inspector._calculate_overall_score = lambda *a, **k: 70
    inspection = _scene_inspection()
    inspector._score_and_analyze("她设定目标并采取行动，随后遭遇冲突。", 1, {}, {}, inspection)
    assert inspection["checks"]["scene_structure"]["evaluation_status"] == "evaluated"
    assert "scene_structure" in inspection["scores"]
