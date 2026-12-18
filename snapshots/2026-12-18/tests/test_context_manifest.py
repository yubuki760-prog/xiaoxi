"""上下文完整度必须保留逐模块 manifest，而不只是失败名称列表。"""
from __future__ import annotations

import pytest

from core.context_builder_ccs import ContextBuilderCCSMixin, _report_to_dict
from core.context_completeness import (
    ContextCompletenessReport,
    ContextModuleResult,
    ModuleInjectionStatus,
)


def test_manifest_preserves_status_requirement_error_and_message():
    report = ContextCompletenessReport(modules={
        "setting_index": ContextModuleResult(
            module_name="setting_index", status=ModuleInjectionStatus.FAILED,
            category="setting", message="索引缺失", error_type="OSError",
            error_message="index unreadable", duration_ms=12.5,
        ),
        "user_preferences": ContextModuleResult(
            module_name="user_preferences", status=ModuleInjectionStatus.NOT_APPLICABLE,
            category="preference", message="未配置用户偏好",
        ),
        "chapter_outline": ContextModuleResult(
            module_name="chapter_outline", status=ModuleInjectionStatus.SUCCESS,
            category="plot", message="machine_outline.json",
        ),
    })

    data = _report_to_dict(report)
    modules = {row["module"]: row for row in data["manifest"]["modules"]}

    assert modules["setting_index"]["status"] == "failed"
    assert modules["setting_index"]["required"] is True
    assert modules["setting_index"]["error_type"] == "OSError"
    assert modules["setting_index"]["error_message"] == "index unreadable"
    assert modules["setting_index"]["duration_ms"] == 12.5
    assert modules["user_preferences"]["required"] is False
    assert modules["user_preferences"]["status"] == "na"
    assert "未配置" in modules["user_preferences"]["message"]
    assert modules["chapter_outline"]["required"] is True
    assert data["manifest"]["coverage_note"]


@pytest.mark.parametrize("module", [
    "user_preferences", "setting_index", "previous_summaries",
    "character_profiles", "last_chapter_events",
])
def test_five_known_provider_failures_keep_real_exception_in_manifest(module):
    builder = ContextBuilderCCSMixin()
    builder._init_ccs()
    builder._ccs_tracker.start_build("chapter")
    builder._ccs_record_failed(
        module, error=OSError(f"{module} unavailable"), message="provider failed",
    )

    data = _report_to_dict(builder._ccs_tracker.finish_build())
    row = next(item for item in data["manifest"]["modules"] if item["module"] == module)

    assert row["status"] == "failed"
    assert row["error_type"] == "OSError"
    assert row["error_message"] == f"{module} unavailable"
    assert row["message"] == "provider failed"
    assert module in data["failed_modules"]
    detail = next(item for item in data["failed_details"] if item["module"] == module)
    assert detail["error_type"] == "OSError"


def test_first_chapter_preferences_and_previous_context_are_explicit_na():
    builder = ContextBuilderCCSMixin()
    builder._init_ccs()
    builder._ccs_tracker.start_build("chapter")
    builder._ccs_record_not_applicable("user_preferences", reason="未配置用户偏好")
    builder._ccs_record_not_applicable("previous_summaries", reason="首章无前情")
    builder._ccs_record_not_applicable("last_chapter_events", reason="首章无前情")

    data = _report_to_dict(builder._ccs_tracker.finish_build())

    assert data["failed_modules"] == []
    assert set(data["not_applicable_modules"]) == {
        "user_preferences", "previous_summaries", "last_chapter_events",
    }
    assert data["manifest"]["failed_required"] == 0


def test_manifest_is_json_serializable_and_na_not_counted_as_failure():
    report = ContextCompletenessReport(modules={
        "previous_summaries": ContextModuleResult(
            module_name="previous_summaries", status=ModuleInjectionStatus.NOT_APPLICABLE,
            message="首章无前情",
        ),
    })
    data = _report_to_dict(report)
    assert data["failed_modules"] == []
    assert data["not_applicable_modules"] == ["previous_summaries"]
    assert data["manifest"]["required_total"] == 1
    assert data["manifest"]["failed_required"] == 0
    assert data["manifest"]["not_applicable"] == ["previous_summaries"]
