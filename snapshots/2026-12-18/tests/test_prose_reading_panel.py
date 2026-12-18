"""N6 独立纯 Python 视图状态与命令契约；不调用 LLM/网络。"""

import ast
import importlib
import json

import pytest

from core.prose_cold_reader import ColdReadRequest, read_prose_cold
from core.prose_local_revision import apply_revision_plan
from core.prose_reading_panel import ReadingPanel, build_reading_view, dispatch_command

TEXT = "他猛地抬头。他突然转身。林远攥着三张工牌。"


def _cold(findings=None, status="ok", **updates):
    result = read_prose_cold(
        ColdReadRequest(text=TEXT, chapter=3, project_id="book"),
        model_call=lambda *args, **kwargs: {"findings": findings or []},
    )
    if status != "ok":
        result["status"] = status
        result["evaluated"] = status == "no_findings"
    result.update(updates)
    return result


def _finding(confidence="high"):
    return {
        "start": 0, "end": 5, "observation": "连续动作解释重复",
        "suggestion": "删去重复解释", "confidence": confidence, "category": "rhythm",
    }


def _revision(replacement="他抬起头。"):
    start, end = 0, TEXT.index("林远")
    return apply_revision_plan(
        TEXT,
        {"replacements": [{"start": start, "end": end, "replacement": replacement}]},
        protected_facts=["三张工牌"],
    )


def _commands(view):
    commands = list(view["actions"])
    for finding in view["findings"]:
        commands.extend(finding["options"])
    return commands


def _command(view, action):
    return next(item for item in _commands(view) if item["action"] == action)


def test_no_findings_empty_and_disabled_are_distinct():
    clean = build_reading_view(_cold(status="no_findings"), text=TEXT)
    assert clean["state"] == "no_findings"
    assert clean["evaluated"] is True
    assert clean["findings"] == []
    assert "没有发现明显影响阅读" in clean["message"]
    assert "100%" not in clean["message"].replace("不是“100% 像人写”的保证", "")

    empty = build_reading_view(_cold(status="insufficient_context"), text="  ")
    assert empty["state"] == "empty"
    assert empty["actions"] == []
    assert empty["message"] == "当前没有可检查的正文。"

    disabled = build_reading_view(
        _cold(status="not_evaluated", reason="cold_read_disabled"), text=TEXT,
    )
    assert disabled["state"] == "disabled"
    assert disabled["actions"] == []
    assert "未启用" in disabled["message"]

    auto_off = build_reading_view(
        _cold(status="not_evaluated", reason="automatic_cold_read_disabled"), text=TEXT,
    )
    assert auto_off["state"] == "not_evaluated"
    assert "尚未自动" in auto_off["message"]
    assert _command(auto_off, "retry")["label"] == "开始冷读"


def test_findings_have_location_reason_options_and_low_confidence_collapsed():
    view = build_reading_view(_cold([_finding("high"), _finding("low")]), text=TEXT)
    assert view["state"] == "findings"
    assert len(view["findings"]) == 2
    high, low = view["findings"]
    assert high["evidence"] == TEXT[0:5]
    assert high["start"] == 0 and high["end"] == 5
    assert high["why"] == "连续动作解释重复"
    assert {option["action"] for option in high["options"]} == {"keep", "revise", "ignore"}
    assert all(option["command_id"] and option["payload"] for option in high["options"])
    assert high["collapsed"] is False
    assert low["collapsed"] is True
    assert low["confidence"] == "low"

    partial = build_reading_view(
        _cold([dict(_finding(), start=90, end=100), _finding()]), text=TEXT,
    )
    assert len(partial["findings"]) == 1
    assert "dropped_invalid_span" in partial["warnings"]

    all_bad = build_reading_view(_cold([dict(_finding(), start=90, end=100)]), text=TEXT)
    assert all_bad["state"] == "not_evaluated"
    assert all_bad["reason"] == "unlocatable_findings"
    assert all_bad["findings"] == []
    assert "无法定位" in all_bad["message"]


@pytest.mark.parametrize(("status", "reason", "word"), [
    ("not_evaluated", "model_call_failed", "未评估"),
    ("parse_failed", "invalid_findings_schema", "解析失败"),
    ("timeout", "model_timeout", "超时"),
])
def test_not_evaluated_parse_and_timeout_never_look_clean(status, reason, word):
    view = build_reading_view(_cold(status=status, reason=reason), text=TEXT)
    assert view["state"] == status
    assert view["evaluated"] is False
    assert view["findings"] == []
    assert view["reason"] == reason
    assert word in view["message"]
    assert _command(view, "retry")["label"] == "重试"


def test_revision_diff_commands_queue_idempotently_without_touching_text():
    report = _revision()
    panel = ReadingPanel(TEXT, project_id="book", chapter=3)
    view = panel.render(_cold([_finding()]), revision=report)
    assert view["state"] == "revision_diff"
    assert view["revision"]["original_text"] == TEXT
    assert view["revision"]["revised_text"] == report["candidate_text"]
    assert view["revision"]["base_hash"] == report["base_hash"]
    assert view["revision"]["candidate_hash"] == report["candidate_hash"]
    assert view["revision"]["spans"][0]["original"] == TEXT[0:TEXT.index("林远")]

    adopt = _command(view, "adopt_revision")
    assert adopt["payload"]["candidate_hash"] == report["candidate_hash"]
    assert adopt["payload"]["expected_version"] == report["state_version"] if "state_version" in report else True
    assert panel.dispatch(adopt["command_id"], adopt["payload"]) == {
        "status": "queued", "command": adopt,
    }
    replay = panel.dispatch(adopt["command_id"], adopt["payload"])
    assert replay["status"] == "queued"
    assert replay["idempotent_replay"] is True
    assert panel.text == TEXT

    revert = _command(view, "revert_revision")
    assert revert["enabled"] is False
    assert panel.dispatch(revert["command_id"], revert["payload"])["status"] == "rejected"

    accepted_report = dict(report, adopted=True, accepted_hash=report["candidate_hash"])
    accepted_report["previous_accepted_hash"] = report["base_hash"]
    accepted = panel.render(_cold([_finding()]), revision=accepted_report)
    revert = _command(accepted, "revert_revision")
    assert revert["enabled"] is True
    result = panel.dispatch(revert["command_id"], revert["payload"])
    assert result["status"] == "queued"
    assert result["command"]["payload"]["previous_accepted_hash"] == report["base_hash"]
    assert panel.text == TEXT


def test_user_edit_conflict_automatically_requires_new_diff():
    report = _revision()
    adopted_text = report["candidate_text"]
    accepted_view = build_reading_view(_cold([_finding()]), text=adopted_text, revision=report)
    assert accepted_view["state"] == "revision_diff"
    assert accepted_view["revision"]["original_available"] is True

    changed = TEXT + "作者手改。"
    view = build_reading_view(_cold([_finding()]), text=changed, revision=report)
    assert view["state"] == "conflict"
    assert "重新生成 diff" in view["message"]
    assert view["revision"]["original_available"] is False
    assert view["revision"]["current_text"] == changed
    adopt = _command(view, "adopt_revision")
    assert adopt["enabled"] is False
    assert adopt["disabled_reason"] == "conflict_requires_rediff"
    assert _command(view, "rediff")["enabled"] is True

    panel = ReadingPanel(changed)
    panel.render(_cold([_finding()]), revision=report)
    result = panel.dispatch(adopt["command_id"], adopt["payload"])
    assert result == {"status": "rejected", "reason": "conflict_requires_rediff"}
    assert panel.text == changed


def test_uncertain_semantic_check_needs_explicit_confirmation():
    report = dict(_revision(), semantic_status="uncertain")
    unconfirmed = build_reading_view(_cold([_finding()]), text=TEXT, revision=report)
    adopt = _command(unconfirmed, "adopt_revision")
    assert adopt["enabled"] is False
    assert adopt["disabled_reason"] == "semantic_uncertain_requires_confirmation"

    confirmed = build_reading_view(
        _cold([_finding()]), text=TEXT, revision=report, confirmed_uncertain=True,
    )
    adopt = _command(confirmed, "adopt_revision")
    assert adopt["enabled"] is True
    assert adopt["payload"]["confirmed_uncertain"] is True

    panel = ReadingPanel(TEXT)
    panel.render(_cold([_finding()]), revision=report, confirmed_uncertain=True)
    panel.render(_cold([_finding()]))
    assert _command(panel.view, "adopt_revision")["enabled"] is True

    failed = build_reading_view(
        _cold([_finding()]), text=TEXT, revision=dict(report, semantic_status="fail"),
        confirmed_uncertain=True,
    )
    assert _command(failed, "adopt_revision")["enabled"] is False


def test_batch_scope_budget_unknown_cost_and_stop():
    panel = ReadingPanel(TEXT, project_id="book", chapter=3)
    batch = {
        "batch_id": "batch-1", "chapters": [3, 4, 5],
        "selected_spans": [{"start": 0, "end": 5}], "max_spans": 8, "max_calls": 3,
        "calls_used": 1, "completed": 1, "total": 3,
        "price_configured": False, "estimated_seconds": 90, "running": True,
    }
    view = panel.render(_cold(), batch=batch)
    assert view["state"] == "batch_running"
    assert view["batch"]["chapter_range"] == "3-5"
    assert view["batch"]["scope"] == [3, 4, 5]
    assert view["batch"]["max_spans"] == 8
    assert view["batch"]["max_calls"] == 3
    assert view["batch"]["remaining_calls"] == 2
    assert view["batch"]["span_count"] == 1
    assert view["batch"]["estimated_cost"] is None
    assert "未配置价格" in view["batch"]["cost_message"]
    assert "90" in view["batch"]["time_message"]
    assert "下一章开始前生效" in view["message"]
    assert "不能中断正在进行的单次模型调用" in view["message"]

    stop = _command(view, "stop_batch")
    result = panel.dispatch(stop["command_id"], stop["payload"])
    assert result["status"] == "stop_requested"
    assert result["command"]["payload"]["batch_id"] == "batch-1"
    replay = panel.dispatch(stop["command_id"], stop["payload"])
    assert replay["status"] == "stop_requested"
    assert replay["idempotent_replay"] is True
    assert panel.text == TEXT


def test_batch_confirmation_and_configured_price_without_amount_stay_honest():
    batch = {
        "batch_id": "batch-2", "chapters": [3, 5], "max_spans": 8, "max_calls": 2,
        "price_configured": True, "running": False, "confirmed": False,
    }
    view = build_reading_view(_cold(), text=TEXT, batch=batch)
    assert view["state"] == "batch_confirmation"
    assert view["batch"]["chapter_range"] == "3、5"
    assert view["batch"]["estimated_cost"] is None
    assert "费用未知" in view["batch"]["cost_message"]
    assert _command(view, "confirm_batch")["payload"]["max_calls"] == 2
    assert _command(view, "cancel_batch")["enabled"] is True


def test_malformed_batch_values_degrade_without_aborting_view():
    batch = {
        "batch_id": "bad", "chapters": [3, None, "x", "5"],
        "max_calls": "bad", "calls_used": None, "max_spans": [],
        "completed": None, "total": "bad", "running": True,
    }
    view = build_reading_view(_cold(), text=TEXT, batch=batch)
    info = view["batch"]
    assert info["scope"] == [3, 5]
    assert info["chapter_range"] == "3、5"
    assert info["max_calls"] == 1
    assert info["remaining_calls"] == 1
    assert info["max_spans"] == 8
    assert info["completed"] == 0
    assert info["total"] == len(info["scope"])


def test_unknown_disabled_tampered_and_stale_commands_are_rejected():
    unsafe = apply_revision_plan(
        TEXT,
        {"replacements": [{"start": 0, "end": len(TEXT), "replacement": "事情结束了。"}]},
        protected_facts=["三张工牌"],
    )
    view = build_reading_view(_cold([_finding()]), text=TEXT, revision=unsafe)
    adopt = _command(view, "adopt_revision")
    assert adopt["enabled"] is False
    assert dispatch_command(view, adopt["command_id"], adopt["payload"])["reason"] == "revision_not_safe"
    assert dispatch_command(view, "not-issued", {}) == {
        "status": "rejected", "reason": "unknown_command",
    }

    findings_view = build_reading_view(_cold([_finding()]), text=TEXT)
    revise = _command(findings_view, "revise")
    tampered = dict(revise["payload"], start=1)
    assert dispatch_command(findings_view, revise["command_id"], tampered)["reason"] == "invalid_payload"

    panel = ReadingPanel(TEXT)
    old = panel.render(_cold([_finding()]))
    old_revise = _command(old, "revise")
    panel.render(_cold(status="timeout", reason="model_timeout"))
    assert panel.dispatch(old_revise["command_id"], old_revise["payload"])["reason"] == "action_unavailable"
    assert panel.text == TEXT


def test_view_is_json_serializable_and_has_no_tk_import():
    source_path = importlib.import_module("core.prose_reading_panel").__file__
    tree = ast.parse(open(source_path, encoding="utf-8").read())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    assert "tkinter" not in roots

    view = build_reading_view(_cold([_finding()]), text=TEXT, revision=_revision())
    encoded = json.dumps(view, ensure_ascii=False)
    assert "连续动作解释重复" in encoded
