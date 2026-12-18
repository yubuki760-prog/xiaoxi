"""终审 CLI 汇总必须识别未覆盖/未检查/空检查，不得把部分覆盖展示为终审完成（GI-20261216-172656-fb373b）。"""
import pytest

from core.writing_command_results import audit_result
from core.writing_command_service import CommandResult


def _run(audit: dict) -> CommandResult:
    return audit_result(
        {"audit": audit},
        result_cls=CommandResult,
        next_action=lambda method, title: {"method": method, "title": title},
    )


def test_coverage_incomplete_check_is_partial():
    result = _run({
        "status": "ok",
        "checks": {"foreshadow": {"status": "current", "coverage_complete": False}},
    })
    assert result.status == "partial"


def test_unchecked_ok_check_is_partial():
    result = _run({
        "status": "ok",
        "checks": {"foreshadow": {"status": "ok", "checked": False}},
    })
    assert result.status == "partial"


@pytest.mark.parametrize("checks", [[], {}])
def test_empty_checks_never_report_complete(checks):
    result = _run({"status": "ok", "checks": checks})
    assert result.status == "partial"


def test_skipped_unverified_and_top_unverified_still_partial():
    assert _run({"status": "ok", "checks": {"a": {"status": "skipped"}}}).status == "partial"
    assert _run({"status": "ok", "checks": {"a": {"status": "unverified"}}}).status == "partial"
    assert _run({"status": "unverified", "checks": {"a": {"status": "ok"}}}).status == "partial"


def test_fully_checked_audit_still_completes():
    result = _run({
        "status": "ok",
        "checks": {
            "foreshadow": {"status": "ok", "checked": True, "coverage_complete": True},
            "timeline": {"status": "current"},
        },
    })
    assert result.status == "complete"
    assert result.ok is True
