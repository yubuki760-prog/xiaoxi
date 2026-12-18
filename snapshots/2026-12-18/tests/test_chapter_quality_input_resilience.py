"""P335: malformed outline/plan/score data must not bypass or crash quality checks."""

from __future__ import annotations

from core.chapter_generation_quality_mixin import ChapterQualityCheckMixin


class _Quality(ChapterQualityCheckMixin):
    def _log(self, *_args, **_kwargs):
        pass

    def _coerce_int(self, value, default):
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return default

    def _cliche_gradient_penalty(self, _value):
        return 0

    def _plot_logic_gradient_penalty(self, _value):
        return 0

    def _apply_soft_deduction(self, parsed, penalty, flag_key, message):
        parsed[flag_key] = message

    def _format_context_summary(self, context, **_kwargs):
        return str(context)


def _quality():
    return _Quality()


def test_outline_context_normalizes_nested_containers():
    q = _quality()

    constraints, characters, world, growth, truth = q._quality_outline_context({
        "constraints": None,
        "characters": None,
        "world_setting": "bad",
        "character_growth_trajectory": [],
        "world_truth_levels": None,
    })

    assert constraints == {}
    assert characters == []
    assert world == {}
    assert growth == {}
    assert truth == {}


def test_prompt_build_accepts_bad_plan_and_outline_shapes():
    q = _quality()

    prompt = q._build_quality_check_prompt(
        "正文", 1, None, chapter_outline="bad",
        outline_data={"constraints": [], "characters": [None, "x"]},
        context=None,
    )

    assert "正文" in prompt
    assert q._get_current_truth_level(1, None) == 1


def test_truth_levels_skip_bad_reveal_rows():
    q = _quality()

    levels = q._get_current_truth_level(3, {
        "reveal_plan": [None, "bad", {"chapter": "x", "level": 5}, {"chapter": 2, "level": 3}],
    })

    assert levels == 3


def test_normalize_quality_result_numeric_score_and_bad_lists():
    q = _quality()

    parsed = q._normalize_quality_result({
        "score": "72",
        "passed": False,
        "issues": None,
        "suggestions": "bad",
    })

    assert parsed["score"] == 72
    assert parsed["passed"] is True


def test_normalize_quality_result_invalid_score_fails_closed():
    q = _quality()

    parsed = q._normalize_quality_result({"score": "not-a-number", "passed": True})

    assert parsed["passed"] is False
    assert parsed["quality_status"] != "passed"


def test_string_score_survives_enforce_gradient_deduction():
    q = _quality()
    q._cliche_gradient_penalty = lambda _value: -3
    q._apply_soft_deduction = lambda parsed, penalty, key, message: parsed.__setitem__(
        "score", max(0, parsed["score"] + penalty),
    )

    parsed = q._normalize_quality_result(
        {"score": "72", "ai_cliche_score": 20},
        {"style_check": {"mode": "enforce"}},
    )

    assert parsed["score"] == 69
    assert parsed["passed"] is True
