"""全书启发式原始分不得被解释为完整事实核验通过。"""
from pathlib import Path

from core.book_final_audit import _CoherenceDimensionAudit


class _Fingerprint:
    chapter_num = 1


class _Engine:
    def extract_chapter_fingerprint(self, *_args):
        return _Fingerprint()

    def _check_timeline_consistency(self, *_args):
        return 100.0, [], []

    def _check_character_consistency(self, *_args):
        return 100.0, [], []

    def _check_foreshadowing_consistency(self, *_args):
        return 100.0, [], []


def _audit(tmp_path: Path) -> _CoherenceDimensionAudit:
    chapters = [{"number": 1, "content": "甲进入西门。"}, {"number": 2, "content": "甲离开西门。"}]
    audit = _CoherenceDimensionAudit(chapters, _Engine())
    audit.set_project_context(tmp_path)
    return audit


def test_perfect_heuristic_score_without_full_state_is_partial(tmp_path):
    result = _audit(tmp_path).run("timeline")
    assert result["average_score"] == 100.0
    assert result["coverage_complete"] is False
    assert result["quality_status"] == "partial"
    assert result["verified"] is False
    assert result["score_scope"] == "executed_heuristic_only"
    assert result["literary_quality_verified"] is False


def test_foreshadow_without_coverage_claim_is_not_verified(tmp_path):
    result = _audit(tmp_path).run("foreshadow")
    assert result["average_score"] == 100.0
    assert result["quality_status"] == "partial" and result["verified"] is False
