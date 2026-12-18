"""PlanRevisionService 显式字数目标的结构化拒绝回归。

从 test_plan_revision_service.py 原样外移（体积红线），断言未放宽：
非正/非整数/未知字段目标必须抛 PlanNumericInputError，禁止静默重算。
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from core.plan_manifest import PlanManifestStore
from core.plan_numeric_policy import PlanNumericInputError
from core.plan_revision_service import PlanRevisionService


class _Result:
    def __init__(self, values):
        self._values = values

    def to_dict(self):
        return {
            **self._values,
            "_number_sources": {
                "total_word_count": {"source": "user_explicit", "locked": True},
                "words_per_chapter": {"source": "default", "locked": False},
                "total_chapters": {"source": "derived", "locked": False},
            },
        }


def _resolver(data):
    total = int(data["total_word_count"])
    width = int(data.get("words_per_chapter") or 2500)
    return _Result({
        "total_word_count": total,
        "words_per_chapter": width,
        "total_chapters": (total + width // 2) // width,
    })


def test_change_words_rejects_non_positive_and_non_numeric_targets(tmp_path: Path) -> None:
    service = PlanRevisionService(tmp_path)
    service.initialize(
        task_id="t1",
        numeric_result=_resolver({"total_word_count": 100000, "words_per_chapter": 2500}),
    )

    for bad in (0, -500, "abc", "", True, 12.5, None, [300000]):
        with pytest.raises(PlanNumericInputError) as caught:
            service.change_total_words(
                task_id="t1", target=bad, numeric_resolver=_resolver,
                effect_key="demand:bad",
            )
        assert "总字数" in str(caught.value)
        assert "invalid literal" not in str(caught.value)

    stored = PlanManifestStore(tmp_path).load()
    assert stored is not None
    assert stored["revision"] == 1
    assert stored["values"]["total_word_count"] == 100000
    assert stored["values"]["total_chapters"] == 40
    assert len(stored["applied_effects"]) == 0


def test_change_word_counts_rejects_bad_mapping_and_unknown_field(tmp_path: Path) -> None:
    service = PlanRevisionService(tmp_path)
    service.initialize(
        task_id="t1",
        numeric_result=_resolver({"total_word_count": 100000, "words_per_chapter": 2500}),
    )

    with pytest.raises(PlanNumericInputError):
        service.change_word_counts(
            task_id="t1", targets={}, numeric_resolver=_resolver, effect_key="demand:empty",
        )
    with pytest.raises(PlanNumericInputError):
        service.change_word_counts(
            task_id="t1", targets={"total_word_count": 0}, numeric_resolver=_resolver,
            effect_key="demand:zero",
        )
    with pytest.raises(PlanNumericInputError):
        service.change_word_counts(
            task_id="t1", targets={"total_word_count": 300000, "words_per_chapter": -1},
            numeric_resolver=_resolver, effect_key="demand:neg-width",
        )
    with pytest.raises(PlanNumericInputError):
        service.change_word_counts(
            task_id="t1", targets={"bogus_field": 5}, numeric_resolver=_resolver,
            effect_key="demand:unknown",
        )
    with pytest.raises(PlanNumericInputError):
        service.change_word_counts(
            task_id="t1", targets=cast(dict[str, int], ["total_word_count"]), numeric_resolver=_resolver,
            effect_key="demand:wrong-type",
        )

    stored = PlanManifestStore(tmp_path).load()
    assert stored is not None
    assert stored["revision"] == 1
    assert stored["values"]["total_word_count"] == 100000
