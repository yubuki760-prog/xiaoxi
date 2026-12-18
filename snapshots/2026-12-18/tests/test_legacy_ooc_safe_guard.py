"""OOC heuristics must not clear warnings without character attribution."""

from __future__ import annotations

from typing import Any

from core.ooc_safe_guard import OOCSafeGuard
from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


class _QualityContext(QualityAIConsistencyMixin):
    def _log(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def _profiles() -> list[dict[str, str]]:
    return [{"name": "林川", "personality": "谨慎"}]


def test_growth_without_matched_character_is_not_likely_growth():
    guard = OOCSafeGuard()
    content = "他终于明白，这些天的逃避无法解决问题，决定直面一切。"

    result = guard.analyze_ooc_suspicion(content, _profiles(), chapter_num=3)

    assert result["matched_characters"] == []
    assert result["is_likely_growth"] is False


def test_unattributed_growth_does_not_clear_ai_issues():
    mixin = _QualityContext()
    content = "他终于明白，这些天的逃避无法解决问题，决定直面一切。"
    original_issues = ["角色行为与设定不一致"]

    consistent, score, issues, suggestions = mixin._apply_ooc_guard(
        content, 3, _profiles(), False, 40, original_issues, ["复检"],
    )

    assert consistent is False
    assert score == 40
    assert issues == original_issues
    assert suggestions == ["复检"]


def test_matched_growth_still_protects_character_arc():
    guard = OOCSafeGuard()
    content = "林川终于明白，这些天的逃避无法解决问题，决定直面一切。"

    result = guard.analyze_ooc_suspicion(content, _profiles(), chapter_num=3)

    assert result["matched_characters"] == ["林川"]
    assert result["is_likely_growth"] is True
    assert result["confidence"] >= 0.6
