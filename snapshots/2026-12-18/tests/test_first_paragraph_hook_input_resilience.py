"""P392: first-paragraph detection/prompting tolerates non-text input.

Audit and plot callers may pass None, bytes or non-mapping outlines from partial
LLM state.  Detection must return the documented empty/failed shape and prompt
construction must not fail; valid scoring stays unchanged.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.first_paragraph_hook_engine import (
    FirstParagraphHookDetector,
    FirstParagraphHookFixer,
    FirstParagraphHookRewriter,
)


@pytest.mark.parametrize("text", [None, 7, b"abc", [], "   "])
def test_detect_non_text_or_empty(text: Any) -> None:
    result = FirstParagraphHookDetector.detect(text)
    assert result["has_hook"] is False
    assert result["hook_score"] == 0
    assert result["hook_type"] == "unknown"
    assert result["issues"]


def test_detect_valid_paragraph_shape() -> None:
    result = FirstParagraphHookDetector.detect("他推开门，看见一具不该存在的尸体。")
    assert 0 <= result["hook_score"] <= 100
    assert isinstance(result["issues"], list)
    assert "positive_scores" in result


def test_prompt_builder_bad_mappings() -> None:
    prompt = FirstParagraphHookRewriter.build_rewrite_prompt(
        cast(Any, None), cast(Any, None), cast(Any, None), "mystery", cast(Any, None)
    )
    assert "这部小说" in prompt
    assert "悬念" in prompt


def test_fixer_non_string_content() -> None:
    fixer = FirstParagraphHookFixer()
    result = fixer.fix_first_paragraph(cast(Any, None), {}, {})
    assert result["success"] is False
    assert result["fixed_content"] is None
    assert result["issues"]


def test_fixer_bad_task_plan_without_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    fixer = FirstParagraphHookFixer()
    monkeypatch.setattr(
        fixer.detector,
        "detect",
        lambda text: {
            "hook_score": 10,
            "has_hook": False,
            "hook_type": "unknown",
            "issues": ["无钩子"],
        },
    )
    monkeypatch.setattr(fixer, "_fph_rewrite_loop", lambda *args: None)
    monkeypatch.setattr(fixer, "_fph_finalize_no_pass", lambda *args: None)
    result = fixer.fix_first_paragraph("普通的一天开始了。", cast(Any, None), cast(Any, None))
    assert result["original_score"] == 10
    assert result["success"] is False
