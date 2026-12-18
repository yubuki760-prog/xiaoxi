"""CCS wrappers must preserve both class-level and instance-level builders."""

from __future__ import annotations

from core.context_builder import ContextBuilder
from core.context_builder_ccs import (
    ContextBuilderCCSMixin,
    _detect_module_status_from_context,
    create_ccs_builder,
    enhance_context_builder,
)


class _BaseBuilder:
    def build_chapter_context(self, project_dir: str = "") -> dict[str, object]:
        return {
            "characters": ["林川"],
            "chapter_outline": {"title": "第一章"},
            "project_dir": project_dir,
        }


def test_class_level_ccs_wrapper_calls_unbound_original():
    builder_type = create_ccs_builder(_BaseBuilder)
    builder = builder_type()

    context = builder.build_chapter_context("/projects/demo")

    assert context["project_dir"] == "/projects/demo"
    assert context["_completeness_score"] >= 0
    assert context["_completeness"]["total_score"] >= 0


def test_instance_enhancement_still_calls_bound_original():
    builder = _BaseBuilder()

    enhance_context_builder(builder)
    context = builder.build_chapter_context("/projects/demo")

    assert context["project_dir"] == "/projects/demo"
    assert "_completeness" in context


def test_disabled_ccs_does_not_add_report():
    builder_type = create_ccs_builder(_BaseBuilder)
    builder = builder_type()
    builder.disable_ccs()

    context = builder.build_chapter_context()

    assert "_completeness" not in context


def test_malformed_sized_field_does_not_break_context_build() -> None:
    class MalformedBuilder(_BaseBuilder):
        def build_chapter_context(self, project_dir: str = "") -> dict[str, object]:
            context = super().build_chapter_context(project_dir)
            context["characters"] = 12345
            return context

    builder_type = create_ccs_builder(MalformedBuilder)
    builder = builder_type()

    context = builder.build_chapter_context("/projects/demo")

    assert context["project_dir"] == "/projects/demo"
    assert context["_completeness"]["failed_count"] >= 1
    assert "character_profiles" in context["_completeness"]["failed_modules"]


def test_missing_fields_are_recorded_without_breaking_result():
    class EmptyBuilder(ContextBuilderCCSMixin):
        pass

    builder = EmptyBuilder()
    builder._init_ccs()
    builder._ccs_tracker.start_build("chapter")

    builder._ccs_record_failed("characters", message="missing")

    report = builder._ccs_tracker.finish_build()
    assert report.modules["characters"].message == "missing"


def _detect(context):
    builder = ContextBuilderCCSMixin()
    builder._init_ccs()
    builder._ccs_tracker.start_build("chapter")
    _detect_module_status_from_context(builder, context)
    return builder._ccs_tracker.finish_build()


def _full_context(chapter=1):
    return {"current_chapter": chapter, "previous_summaries": [], "world_setting": "设定与角色",
            "characters": [], "chapter_outline": [{"chapter": chapter}], "last_chapter_key_events": []}


def test_first_chapter_without_previous_summary_is_not_a_failure():
    report = _detect(_full_context(chapter=1))

    assert "previous_summaries" not in report.failed_modules
    assert "previous_summaries" not in report.degraded_modules
    assert "last_chapter_events" not in report.failed_modules
    assert "last_chapter_events" not in report.degraded_modules
    assert "setting_index" not in report.failed_modules
    assert report.total_score >= 80, report.summary()
    assert report.by_category["plot"] == 100.0
    assert report.by_category["preference"] == 100.0
    assert report.by_category["setting"] == 100.0


def test_missing_summary_after_first_chapter_still_degrades():
    report = _detect(_full_context(chapter=3))

    assert "previous_summaries" in report.degraded_modules
    assert "last_chapter_events" in report.degraded_modules


def test_explicit_setting_index_is_success():
    context = _full_context()
    context["setting_index"] = {"主角": {"name": "林越"}}

    report = _detect(context)

    assert report.modules["setting_index"].status.value == "success"


def _preference_builder(monkeypatch, error=None):
    class _Preferences:
        def get_preferences_for_task(self, task_id):
            if error:
                raise error
            return []

    monkeypatch.setattr("core.preference_learner.PreferenceLearner", _Preferences)
    builder = ContextBuilder()
    enhance_context_builder(builder)
    builder._ccs_tracker.start_build("chapter")
    return builder


def test_empty_preferences_are_skipped_not_failed(monkeypatch):
    builder = _preference_builder(monkeypatch)
    context = {}
    builder._cbc_load_user_prefs("task-1", context)
    module = builder._ccs_tracker.finish_build().modules["user_preferences"]
    assert module.status.value == "na"
    assert context["user_preferences"] == ""


def test_preference_load_exception_still_failed(monkeypatch):
    builder = _preference_builder(monkeypatch, OSError("preferences unavailable"))
    context = {}
    builder._cbc_load_user_prefs("task-1", context)
    module = builder._ccs_tracker.finish_build().modules["user_preferences"]
    assert module.status.value == "failed"
    assert "preferences unavailable" in module.error_message
    assert context["user_preferences"] == ""
