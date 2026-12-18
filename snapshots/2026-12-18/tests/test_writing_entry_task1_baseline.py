"""写作中心 Task 1：防撞、入口清单与真实 Tk 基线守卫。

未来阶段的失败探针保存在：
test_output/writing_entry_execution_20261205/red_future_probes.py。
对应阶段实现时必须将探针迁入正式测试并先确认 RED，禁止在 tests/ 使用 xfail/skip。
所有测试仅读取源码/执行证据；不迁移真实项目、不调用真实模型。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "test_output" / "writing_entry_execution_20261205"
SPEC = ROOT / ".trae" / "specs" / "writing-entry-accessibility-20261205" / "tasks.md"


def test_task1_inventory_covers_all_entry_surfaces():
    """TR-1.1：基线覆盖 GUI、托盘/热键、CLI、打包与动态动作。"""
    expected = {
        "gui": ROOT / "core" / "gui.py",
        "quick_actions": ROOT / "core" / "gui_quick_actions.py",
        "tray": ROOT / "xiaoxi_background_agent.py",
        "hotkey": ROOT / "core" / "hotkey_manager.py",
        "cli": ROOT / "main.py",
        "packaging_entry": ROOT / "packaging" / "xiaoxi_entry.py",
        "packaging_spec": ROOT / "packaging" / "xiaoxi.spec",
    }
    assert all(path.is_file() for path in expected.values())
    inventory = json.loads((OUT / "entry_inventory.json").read_text(encoding="utf-8"))
    assert set(inventory["surfaces"]) == set(expected)
    assert inventory["summary"]["visible_actions"] > 0
    assert inventory["parallel_guard"]["status"] in {"clear", "blocked"}
    assert inventory["parallel_guard"]["files"]


def test_task1_parallel_guard_records_conflict_files():
    data = json.loads((OUT / "baseline.json").read_text(encoding="utf-8"))
    for relative in (
        "core/ai_controller.py", "core/ai_controller_helpers.py",
        "core/gui.py", "main.py",
    ):
        assert data["files"][relative]["sha1"]
        assert data["files"][relative]["mtime"]
    assert data["ledger"]["baseline_snapshot"].startswith("snapshot_")
    assert data["scope"]["production_edits"] is False
    assert data["scope"]["real_project_migration"] is False
    assert data["parallel_guard"]["conflicted"]


def test_task1_real_tk_control_tree_evidence():
    data = json.loads((OUT / "tk_control_inventory.json").read_text(encoding="utf-8"))
    assert data["status"] == "ok"
    assert data["main_controls"] > 0
    assert data["popup_controls"] > 0
    # 基线阶段如实记录缺口；这些断言在 Task 6/8 落地时必须由新入口契约替代。
    assert data["writing_center_present"] is False
    assert data["full_book_export_present"] is False


def test_task1_red_probes_are_preserved_outside_test_assets():
    source = (OUT / "red_future_probes.py").read_text(encoding="utf-8")
    assert source.count("@pytest.mark.xfail") == 14
    assert "test_red_task_planner_rebind_project" in source
    assert "test_red_book_run_requires_explicit_manual_resume" in source
    assert "test_red_runner_has_lease_heartbeat_wiring" in source
    assert "test_red_cli_eof_has_clean_exit_branch" in source
    result = (OUT / "red_future_pytest.txt").read_text(encoding="utf-8-sig")
    assert result.count("XFAIL tests/") == 14


def test_task1_task_status_and_completion_evidence():
    text = SPEC.read_text(encoding="utf-8")
    section = text.split("## Task 1:", 1)[1].split("## Task 2:", 1)[0]
    assert "**Status**: `completed`" in section
    assert "TR-1.1" in section and "TR-1.2" in section and "TR-1.3" in section
    assert "Completion Evidence" in section
    assert "entry_inventory.json" in section
    assert "baseline.json" in section
