# -*- coding: utf-8 -*-
"""僵尸计划复活劫持回归（批5 2026-12-03）。

病灶：_pending_outline_plan_search_all 旧版「只要大纲文件存在，无论当前状态是什么，
都修复并返回」——completed/failed 终态计划被 _pending_outline_plan_repair_status
复活为 outline_generated 并劫持 _find_pending_outline_task_plan（run6 实证：
task_59bc29bf7987 被退役 completed 后于 OUT-08 阶段复活，OUT-07 修复绑定到错误工程）。

契约：
1. completed/failed 终态计划即使大纲文件存在，也不得被复活（status 不被改写）、不得被返回；
2. 状态漂移但大纲存在的非终态计划（如 planned）照常修复为 outline_generated 并返回；
3. 候选混合时只返回非终态计划。
"""
import json
from pathlib import Path

import core.ai_controller as aic


def _mk_proj_with_outline(tmp_path: Path, name: str) -> str:
    """造一个带 machine_outline.json（>10 字节）的工程目录。"""
    proj = tmp_path / name
    (proj / "01_大纲").mkdir(parents=True, exist_ok=True)
    (proj / "01_大纲" / "machine_outline.json").write_text(
        json.dumps({"chapters": [{"title": "第一章", "summary": "测试"}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    return str(proj)


class _StubPlanner:
    def __init__(self, tasks):
        self._tasks = list(tasks)
        self.saved = []

    def list_all_tasks(self):
        return list(self._tasks)

    def _save_plan(self, plan):
        self.saved.append(plan)


class _StubSelf:
    """最小 self：满足 _pending_outline_plan_* 系列函数的属性面。"""

    def __init__(self, tasks, pid="proj_a"):
        self.task_planner = _StubPlanner(tasks)
        self.current_project_id = pid
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append(str(msg))


def test_completed_plan_with_outline_is_not_resurrected(tmp_path):
    """终态 completed 计划：大纲存在也不复活、不返回。"""
    proj = _mk_proj_with_outline(tmp_path, "proj_a")
    plan = {"task_id": "task_dead01", "status": "completed", "project_dir": proj,
            "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T00:00:00"}
    stub = _StubSelf([plan])
    tid, fixed = aic._pending_outline_plan_search_all(stub)
    assert tid is None and fixed is None, f"completed 终态计划不应被返回，实际返回 {tid}"
    assert plan["status"] == "completed", f"completed 计划被复活为 {plan['status']}"


def test_failed_plan_with_outline_is_not_resurrected(tmp_path):
    """终态 failed 计划：大纲存在也不复活、不返回。"""
    proj = _mk_proj_with_outline(tmp_path, "proj_a")
    plan = {"task_id": "task_dead02", "status": "failed", "project_dir": proj,
            "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T00:00:00"}
    stub = _StubSelf([plan])
    tid, fixed = aic._pending_outline_plan_search_all(stub)
    assert tid is None and fixed is None, f"failed 终态计划不应被返回，实际返回 {tid}"
    assert plan["status"] == "failed", f"failed 计划被复活为 {plan['status']}"


def test_drifted_plan_with_outline_is_still_repaired(tmp_path):
    """非终态漂移计划（planned）：大纲存在照常修复为 outline_generated 并返回。"""
    proj = _mk_proj_with_outline(tmp_path, "proj_a")
    plan = {"task_id": "task_live01", "status": "planned", "project_dir": proj,
            "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T00:00:00"}
    stub = _StubSelf([plan])
    tid, fixed = aic._pending_outline_plan_search_all(stub)
    assert tid == "task_live01", f"非终态计划应被返回，实际 {tid}"
    assert isinstance(fixed, dict) and fixed.get("status") == "outline_generated", (
        f"漂移计划应修复为 outline_generated，实际 {fixed.get('status') if isinstance(fixed, dict) else fixed}")


def test_mixed_candidates_only_live_plan_returned(tmp_path):
    """候选混合（终态在前+新鲜 updated_at）：只返回非终态计划，不被僵尸计划劫持。"""
    proj = _mk_proj_with_outline(tmp_path, "proj_a")
    zombie = {"task_id": "task_zombie01", "status": "completed", "project_dir": proj,
              "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T23:59:59"}
    live = {"task_id": "task_live02", "status": "planned", "project_dir": proj,
            "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T00:00:00"}
    stub = _StubSelf([zombie, live])
    tid, fixed = aic._pending_outline_plan_search_all(stub)
    assert tid == "task_live02", f"应返回活计划 task_live02，实际 {tid}"
    assert zombie["status"] == "completed", f"僵尸计划被复活为 {zombie['status']}"


def test_find_pending_outline_skips_terminal_only(tmp_path):
    """整链 _find_pending_outline_task_plan：仅有终态候选时返回 (None, None)。"""
    proj = _mk_proj_with_outline(tmp_path, "proj_a")
    plan = {"task_id": "task_dead03", "status": "completed", "project_dir": proj,
            "total_chapters": 10, "project_id": "proj_a", "updated_at": "2026-12-03T00:00:00"}
    stub = _StubSelf([plan])
    stub._get_active_task_plan = lambda: (None, None)  # 无活跃任务 → 走 search_all 兜底
    tid, fixed = aic.AIController._find_pending_outline_task_plan(stub)
    assert tid is None and fixed is None, f"终态独占时不应劫持任务查找，实际返回 {tid}"
    assert plan["status"] == "completed", f"completed 计划被复活为 {plan['status']}"
