"""原生引擎建设计划的路径边界与状态持久化回归。"""
from __future__ import annotations

import json

from core.native_engine_experience_optimizer import NativeEngineExperienceOptimizer
from core.native_engine_self_builder import NativeEngineSelfBuilder


def _builder(tmp_path):
    return NativeEngineSelfBuilder(tmp_path)


def test_plan_id_cannot_escape_plan_directory(tmp_path):
    builder = _builder(tmp_path)
    outside = tmp_path / "escape.json"

    loaded = builder._load_plan("../../../../escape")
    approved = builder.approve_plan("..\\..\\escape")

    assert loaded is None
    assert approved == {"success": False, "error": "invalid_plan_id"}
    assert not outside.exists()


def test_duplicate_requirement_keeps_existing_approval_and_history(tmp_path):
    builder = _builder(tmp_path)
    created = builder.create_build_plan("增加本地路由规则")
    plan_id = created["plan"]["id"]
    assert builder.approve_plan(plan_id, reviewer="tester")["success"] is True

    repeated = builder.create_build_plan("增加本地路由规则")

    assert repeated["plan"]["status"] == "approved"
    assert repeated["plan"]["history"][-1]["by"] == "tester"
    assert repeated["plan_file"] == created["plan_file"]


def test_list_plans_skips_non_object_and_bad_status(tmp_path):
    builder = _builder(tmp_path)
    builder.plan_dir.mkdir(parents=True, exist_ok=True)
    (builder.plan_dir / "native_engine_plan_bad.json").write_text(
        json.dumps([]), encoding="utf-8"
    )
    (builder.plan_dir / "native_engine_plan_ok.json").write_text(
        json.dumps({"id": "ok", "status": "pending_review"}), encoding="utf-8"
    )

    plans = builder.list_plans()

    assert [plan["id"] for plan in plans] == ["ok"]


def test_capability_matrix_non_object_entries_do_not_crash_update(tmp_path):
    builder = _builder(tmp_path)
    builder.capability_file.write_text(
        json.dumps({"capabilities": ["bad", {"name": "old"}], "total": 2}),
        encoding="utf-8",
    )

    result = builder.update_capability("new", description="新能力")

    assert result["success"] is True
    matrix = builder.get_capability_matrix()
    assert [item["name"] for item in matrix["capabilities"]] == ["old", "new"]
    assert matrix["total"] == 2


def test_reject_persists_status_history_and_reason(tmp_path):
    builder = _builder(tmp_path)
    plan_id = builder.create_build_plan("待拒绝需求")["plan"]["id"]

    result = builder.reject_plan(plan_id, reason="范围不清")

    assert result["success"] is True
    saved = builder._load_plan(plan_id)
    assert saved["status"] == "rejected"
    assert saved["rejection_reason"] == "范围不清"
    assert saved["history"][-1]["to"] == "rejected"


def test_complete_and_verify_do_not_restore_stale_status(tmp_path):
    builder = _builder(tmp_path)
    plan_id = builder.create_build_plan("完整生命周期需求")["plan"]["id"]
    builder.approve_plan(plan_id)
    builder.start_execution(plan_id)

    completed = builder.complete_execution(plan_id, result_summary="已实施")
    assert completed["success"] is True
    assert builder._load_plan(plan_id)["status"] == "completed"

    verified = builder.verify_plan(plan_id, passed=True, notes="测试通过")
    assert verified["success"] is True
    saved = builder._load_plan(plan_id)
    assert saved["status"] == "verified"
    assert saved["result_summary"] == "已实施"
    assert saved["verification"]["passed"] is True
    assert len(saved["history"]) == 4


def test_failed_status_save_does_not_report_success(tmp_path, monkeypatch):
    builder = _builder(tmp_path)
    plan_id = builder.create_build_plan("持久化失败测试")["plan"]["id"]

    def failed_save(path, data):
        assert path == builder.plan_dir / f"native_engine_plan_{plan_id}.json"
        assert data["status"] == "approved"
        return {"success": False, "error": "disk_full"}

    monkeypatch.setattr("core.native_engine_self_builder.safe_dump_json", failed_save)
    result = builder.approve_plan(plan_id)

    assert result == {"success": False, "error": "disk_full"}
    monkeypatch.undo()
    assert builder._load_plan(plan_id)["status"] == "pending_review"


def test_optimizer_records_plan_save_failure_without_keyerror(tmp_path, monkeypatch):
    optimizer = NativeEngineExperienceOptimizer(tmp_path)
    issue = {"issue_type": "runtime", "summary": "运行失败", "safe_action": "create_build_plan"}
    monkeypatch.setattr(optimizer, "_read_logs", list)
    monkeypatch.setattr(optimizer, "_detect_issues", lambda logs: [issue])
    monkeypatch.setattr(optimizer, "_llm_analyze_logs", lambda logs, issues: None)
    monkeypatch.setattr(optimizer, "_generate_and_apply_patches", lambda issues: ([], []))
    monkeypatch.setattr(optimizer, "_write_runtime_rules", lambda issues: [])
    monkeypatch.setattr(optimizer, "_write_report", lambda report: None)

    def failed_create(requirement: str, context: dict | None = None):
        assert requirement == "运行失败"
        assert context is not None
        assert context["source"] == "experience_logs"
        return {"success": False, "error": "disk_full"}

    monkeypatch.setattr(optimizer.builder, "create_build_plan", failed_create)

    report = optimizer.optimize_from_logs()

    assert report["plan_count"] == 0
    assert report["plans"] == []
    assert report["plan_errors"] == [{"issue_type": "runtime", "error": "disk_full"}]
