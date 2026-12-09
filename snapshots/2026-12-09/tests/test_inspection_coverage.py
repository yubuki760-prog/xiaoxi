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
