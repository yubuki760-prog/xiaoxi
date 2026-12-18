"""弧初稿必须先规范化引号，再送 AI 与机械验收，避免审查不同正文版本。"""
from __future__ import annotations

from core.arc_chapter_rewrite import inspect_arc_chapter


def test_ai_inspection_receives_normalized_prose_and_hash_matches_evaluated_content():
    calls = []

    class Inspector:
        def inspect_chapter(self, **kwargs):
            calls.append(kwargs["content"])
            return {"score": 90, "passed": True, "dimension_scores": {}}

    class Host:
        quality_inspector = Inspector()

        def _gcb_build_outline_context(self, task_id, task_plan):
            return {"chapters": []}

    raw = "“别乱动…\"她低声说。\n\n他停在门口。"
    inspection, decision, _ctx, generation_res = inspect_arc_chapter(
        Host(), {"project_dir": "", "quality_rules": {}}, "task", 2, raw, 90,
    )
    assert calls and calls[0].count('"') == 0
    assert "”她低声说" in calls[0]
    assert generation_res["content"] == calls[0]
    assert generation_res["quote_normalization"]["replacements"] == 1
    assert decision.passed is True
