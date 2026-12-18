"""旧质检信封与报告不得伪造评估覆盖率"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.legacy_compatibility_upgrader import LegacyCompatibilityUpgrader


def test_legacy_envelope_is_read_without_inventing_evaluation():
    from core.quality_envelope import normalize_quality_envelope

    legacy = {
        "overall_score": 78, "passed": True,
        "scores": {"character_consistency": 81},
        "issues": ["节奏偏慢"], "unknown_future_field": {"kept": True},
    }
    normalized = normalize_quality_envelope(legacy)

    assert normalized["schema"] == "legacy"
    assert normalized["overall_score"] == 78
    assert normalized["issues"] == ["节奏偏慢"]
    assert normalized["raw"] == legacy
    assert normalized["coverage"] is None
    assert normalized["unverified"] == []
    assert "dimension_scores" not in normalized










def test_legacy_report_render_states_coverage_is_unverified():
    from core.quality_report_rendering import build_quality_report_md

    markdown = build_quality_report_md(1, "旧章", {"score": 76, "issues": []})

    assert "legacy_coverage_unverified" in markdown
    assert "评分覆盖率" not in markdown
    new_unverified = build_quality_report_md(1, "新章", {
        "score": None, "coverage": None, "score_basis": "unverified", "dimension_scores": {},
    })
    assert "legacy_coverage_unverified" not in new_unverified
