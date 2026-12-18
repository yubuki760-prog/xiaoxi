from __future__ import annotations

from core.context_builder_ccs import (
    ContextBuilderCCSMixin,
    _detect_module_status_from_context,
)


def test_explicit_setting_failure_is_not_overwritten_by_world_setting():
    builder = ContextBuilderCCSMixin()
    builder._init_ccs()
    builder._ccs_tracker.start_build("chapter")
    builder._ccs_record_failed("setting_index", message="index rebuild failed")
    context = {
        "current_chapter": 1,
        "previous_summaries": [],
        "world_setting": "完整世界设定",
        "characters": [],
        "chapter_outline": {"title": "第一章"},
        "last_chapter_key_events": [],
    }

    _detect_module_status_from_context(builder, context)
    report = builder._ccs_tracker.finish_build()

    assert report.modules["setting_index"].status.value == "failed"
    assert report.modules["setting_index"].message == "index rebuild failed"
    assert "setting_index" in report.failed_modules


def test_key_events_keep_story_order_after_score_selection():
    from core.context_text_processing_mixin import ContextTextProcessingMixin

    first = "沈砚秋抵达档案馆并发现旧案编号"
    second = "她随后确认编号属于失踪案件"
    third = "沈砚秋最终离开档案馆并决定追查证人"
    content = f"{first}。{second}。{third}。"

    processor = ContextTextProcessingMixin()
    events = processor.extract_key_events(content, 1)

    assert events == [first, second, third]
