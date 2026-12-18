"""评审证据失实先同稿复核一次；不得直接驱动正文盲重写，也不得忽略未决证据。"""
from __future__ import annotations

from core.arc_chapter_rewrite import inspect_arc_chapter_with_recheck


def _inspection(conflict: bool, *, mechanical: bool = False):
    return {
        "score": 80, "passed": not conflict,
        "evidence_conflict": conflict, "claims_unverified": conflict,
        "l0_violations": ["quality_evidence_unresolved"] if conflict else [],
        "mechanical_issues": ["引号错误"] if mechanical else [],
        "issues": ["禁令指控缺少可定位原文或引文失实"] if conflict else [],
        "dimension_scores": {}, "coverage": 0.9,
    }


def test_conflict_triggers_one_same_content_recheck_then_uses_clean_result():
    calls = []

    class Inspector:
        def __init__(self):
            self.n = 0

        def inspect_chapter(self, **kwargs):
            calls.append(kwargs["content"])
            self.n += 1
            return _inspection(self.n == 1)

    class Host:
        quality_inspector = Inspector()

        def _gcb_build_outline_context(self, *args):
            return {"chapters": []}

    inspection, decision, _ctx, gen = inspect_arc_chapter_with_recheck(
        Host(), {}, "task", 1, "正文", 80,
    )
    assert len(calls) == 2 and calls[0] == calls[1] == "正文"
    assert inspection["evidence_recheck"]["attempts"] == 1
    assert decision.passed is True


def test_second_conflict_remains_blocked_and_does_not_loop():
    class Inspector:
        def __init__(self):
            self.n = 0

        def inspect_chapter(self, **kwargs):
            self.n += 1
            return _inspection(True)

    class Host:
        quality_inspector = Inspector()

        def _gcb_build_outline_context(self, *args):
            return {"chapters": []}

    inspection, decision, _ctx, _gen = inspect_arc_chapter_with_recheck(
        Host(), {}, "task", 1, "正文", 80,
    )
    assert Host.quality_inspector.n == 2
    assert decision.passed is False
    assert "quality_evidence_unresolved" in decision.l0_violations


def test_real_mechanical_failure_does_not_spend_recheck():
    class Inspector:
        def __init__(self):
            self.n = 0

        def inspect_chapter(self, **kwargs):
            self.n += 1
            return _inspection(True, mechanical=True)

    class Host:
        quality_inspector = Inspector()

        def _gcb_build_outline_context(self, *args):
            return {"chapters": []}

    _inspection_result, decision, _ctx, _gen = inspect_arc_chapter_with_recheck(
        Host(), {}, "task", 1, "“这一句对白跨段\n\n”他继续向前走。", 80,
    )
    assert Host.quality_inspector.n == 1
    assert decision.passed is False
