"""开篇语义评分拒绝非有限数值，防止 NaN/Infinity 污染质量结果。"""

from typing import Any, cast

import pytest

import core.opening_semantic_llm as oslm
from tests.test_opening_semantic_llm import VALID_PAYLOAD


@pytest.mark.parametrize("field", ["scores", "confidence"])
def test_validate_rejects_non_finite_numbers(field):
    bad = cast(Any, dict(VALID_PAYLOAD))
    if field == "scores":
        scores = cast(dict[str, int], VALID_PAYLOAD["scores"])
        bad["scores"] = dict(scores, hook_strength=float("nan"))
    else:
        bad["confidence"] = float("inf")

    ok, normalized, reason = oslm.validate_semantic_output(bad)

    assert ok is False
    assert normalized is None
    assert "有限" in reason or "非数值" in reason
