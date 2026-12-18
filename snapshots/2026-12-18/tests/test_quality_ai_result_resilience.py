"""P336: shared AI consistency verdicts must not pass on non-finite scores or bad rows."""

from __future__ import annotations

from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


class _Quality(QualityAIConsistencyMixin):
    quality_pass_threshold = 70

    def _log(self, *_args, **_kwargs):
        pass


def _quality():
    return _Quality()


def test_non_finite_or_invalid_score_is_unevaluated():
    q = _quality()
    for score in (None, "bad", float("nan"), float("inf"), -float("inf")):
        result = q._ai_standard_result({"is_consistent": True, "score": score})
        assert result["passed"] is False
        assert result["not_evaluated"] is True


def test_string_false_verdict_does_not_pass():
    q = _quality()

    result = q._ai_standard_result({"is_consistent": "false", "score": 95})

    assert result["passed"] is False


def test_non_boolean_truthy_verdict_is_not_treated_as_consistent():
    q = _quality()

    result = q._ai_standard_result({"is_consistent": [], "score": 95})

    assert result["passed"] is False
    assert result["not_evaluated"] is True


def test_issues_and_suggestions_string_not_indexed_by_character():
    q = _quality()

    result = q._ai_standard_result({
        "is_consistent": False, "score": 40,
        "issues": "剧情断裂", "suggestions": "重写",
    })

    assert result["issue"] == "剧情断裂"
    assert result["suggestion"] == "重写"


def test_explicit_issues_override_is_normalized():
    q = _quality()

    result = q._ai_standard_result(
        {"is_consistent": True, "score": 90},
        issues=None, suggestions=None,
    )
    assert result["passed"] is True


def test_revelation_findings_skip_bad_values_and_keep_dicts():
    values = [None, "", "无提前揭露", {"text": "证据", "quote": "原文"}, 7]

    findings = _Quality._actual_revelation_findings(values)

    assert findings == [{"text": "证据", "quote": "原文"}, 7]
