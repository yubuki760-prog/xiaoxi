"""Non-finite LLM weight directives must not corrupt score dimensions."""

from __future__ import annotations

import math
from typing import Any, cast

import pytest

from core.dynamic_narrative_profile import apply_profile_to_dimensions


def _dimensions() -> list[dict[str, Any]]:
    return [
        {"id": "world", "base_weight": 0.2, "weight": 0.2},
        {"id": "character", "base_weight": 0.3, "weight": 0.3},
    ]


@pytest.mark.parametrize("delta", [float("nan"), float("inf"), float("-inf"), "bad"])
def test_invalid_weight_delta_is_ignored(delta):
    dimensions = _dimensions()

    apply_profile_to_dimensions(dimensions, {
        "dimension_weight_directives": [
            {"dimension_id": "world", "weight_delta": delta},
        ],
    })

    assert all(math.isfinite(dim["weight"]) for dim in dimensions)
    assert math.isclose(sum(dim["weight"] for dim in dimensions), 1.0)


def test_non_finite_existing_weight_falls_back_to_base():
    dimensions = _dimensions()
    dimensions[0]["weight"] = float("nan")
    dimensions[1]["weight"] = float("inf")

    apply_profile_to_dimensions(dimensions, {"dimension_weight_directives": []})

    assert all(math.isfinite(dim["weight"]) for dim in dimensions)
    assert math.isclose(sum(dim["weight"] for dim in dimensions), 1.0)


def test_string_existing_weight_does_not_zero_dimension():
    dimensions = _dimensions()
    dimensions[0]["weight"] = cast(Any, "bad")

    apply_profile_to_dimensions(dimensions, {"dimension_weight_directives": []})

    assert dimensions[0]["weight"] > 0
    assert math.isclose(sum(dim["weight"] for dim in dimensions), 1.0)


def test_missing_weight_uses_existing_zero_default():
    dimensions = [{"id": "world", "base_weight": 0.2}]

    apply_profile_to_dimensions(dimensions, {"dimension_weight_directives": []})

    assert dimensions[0]["weight"] == 0


def test_valid_directive_still_changes_relative_weights():
    dimensions = _dimensions()

    apply_profile_to_dimensions(dimensions, {
        "dimension_weight_directives": [
            {"dimension_id": "world", "weight_delta": 0.2},
        ],
    })

    assert dimensions[0]["weight"] > dimensions[1]["weight"]
    assert math.isclose(sum(dim["weight"] for dim in dimensions), 1.0)
