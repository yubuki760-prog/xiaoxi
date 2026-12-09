# -*- coding: utf-8 -*-
"""#6 get_task_by_project 无定义问题——TDD 守卫（修正版：对齐真实活区契约）。

根因两层：
1. ProgressTracker 无 get_task_by_project（其数据模型 progress_*.json 仅按
   task_id 存储，根本无法回答项目→任务反查）；
2. 活调用侧 AIControllerHelperMixin._get_current_task_id 的 hasattr 守卫指向
   不存在的方法恒 False，静默跳过，task_id 兜底链饿死。

修复契约（映射权威归属）：TaskPlanner 存双 ID（task_id + project_id 派生
proj_{task_id[:8]}、ensure_project_id 维护），get_task_by_project 落在
TaskPlanner；活调用侧守卫/调用改指向 task_planner。

活区事实（防误指死区）：ai_controller.py 后半部分
_fast_extract_explicit_spec() 内部是官方标注死区（内含死区版
_get_active_task_id/_get_current_task_id，hasattr(AIController, ...) 为
False，零调用点），唯一活契约是 helpers 的 mixin 方法。死区版同名函数
也统一为 task_planner 契约，防死区复活时错接。
"""
import ast
import inspect
import os
import tempfile
import threading
import unittest

from core import ai_controller as ac
from core import ai_controller_helpers as ach
from core.task_planner import TaskPlanner

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AC_PATH = os.path.join(ROOT, "core", "ai_controller.py")


class _StubPlanner:
    """带 get_task_by_project 的计划器桩。"""

    def __init__(self, resolved):
        self._resolved = resolved
        self.calls = []

    def list_all_tasks(self):
        return []

    def list_pending_tasks(self):
        return []

    def _safe_pending_tasks(self):
        return []

    def get_task_by_project(self, project_id):
        self.calls.append(project_id)
        return self._resolved


class _StubController:
    def __init__(self, planner):
        self.task_planner = planner
        self.current_project_id = "proj_target"
        self.current_task_id = None

    def _safe_pending_tasks(self):
        return []

    def _log(self, *args, **kwargs):
        pass


class GetTaskByProjectWiringTests(unittest.TestCase):
    def _make_planner(self, plans_dir):
        planner = TaskPlanner.__new__(TaskPlanner)
        planner.plans_dir = plans_dir
        planner._lock = threading.Lock()
        planner.log_callback = None
        return planner

    def test_task_planner_get_task_by_project_resolves_mapping(self):
        """契约行为：project_id 精确命中 → task_id 前缀兜底 → 未知 None。"""
        self.assertTrue(hasattr(TaskPlanner, "get_task_by_project"))
        with tempfile.TemporaryDirectory() as td:
            import json
            planner = self._make_planner(td)
            # 精确命中：project_id 字段一致
            with open(os.path.join(td, "a.json"), "w", encoding="utf-8") as f:
                json.dump({"task_id": "task_aaaaaaaaaaaa", "project_id": "proj_target",
                           "updated_at": "2026-10-08T10:00:00", "status": "pending"}, f, ensure_ascii=False)
            # 前缀兜底：project_id 缺失，task_id 以 project_id 开头
            with open(os.path.join(td, "b.json"), "w", encoding="utf-8") as f:
                json.dump({"task_id": "proj_tar_tail_xxx", "updated_at": "2026-10-08T11:00:00",
                           "status": "pending"}, f, ensure_ascii=False)
            # 不匹配
            with open(os.path.join(td, "c.json"), "w", encoding="utf-8") as f:
                json.dump({"task_id": "task_zzzzzzzzzzzz", "project_id": "proj_other",
                           "updated_at": "2026-10-08T12:00:00", "status": "pending"}, f, ensure_ascii=False)

            hit = planner.get_task_by_project("proj_target")
            self.assertIsNotNone(hit, "精确 project_id 命中必须返回计划")
            self.assertEqual(hit.get("task_id"), "task_aaaaaaaaaaaa")

            prefix_hit = planner.get_task_by_project("proj_tar")
            self.assertIsNotNone(prefix_hit, "task_id 前缀兜底必须返回计划")

            self.assertIsNone(planner.get_task_by_project("proj_nonexistent"),
                              "未知 project_id 必须返回 None（不臆造）")

    def test_ensure_project_id_does_not_log_success_when_update_plan_fails(self):
        planner = TaskPlanner.__new__(TaskPlanner)
        logs = []
        updates = []
        planner._log = lambda message, level="INFO": logs.append((level, message))
        planner.get_plan = lambda task_id: {"task_id": task_id, "project_id": "proj_old"}
        planner.update_plan = lambda task_id, updates_map: (
            updates.append((task_id, updates_map)) or False
        )

        result = planner.ensure_project_id("task_1", "proj_new")

        self.assertIsNone(result)
        self.assertEqual(updates, [("task_1", {"project_id": "proj_new"})])
        self.assertFalse(any("已将任务" in message for _, message in logs), logs)
        self.assertTrue(any(level == "ERROR" and "关联项目失败" in message for level, message in logs), logs)

    def test_ensure_project_id_real_save_rejection_does_not_log_success(self):
        planner = TaskPlanner.__new__(TaskPlanner)
        logs = []
        plan = {"project_id": "proj_old"}  # 缺失 task_id，_save_plan 会真实拒绝
        planner._log = lambda message, level="INFO": logs.append((level, message))
        planner.get_plan = lambda task_id: plan

        self.assertIsNone(planner.ensure_project_id("task_1", "proj_new"))

        self.assertFalse(any("已将任务" in message for _, message in logs), logs)
        self.assertTrue(any("缺少 task_id" in message for _, message in logs), logs)
        self.assertTrue(any(level == "ERROR" and "关联项目失败" in message for level, message in logs), logs)

    def test_ensure_project_id_success_and_already_linked_keep_contract(self):
        planner = TaskPlanner.__new__(TaskPlanner)
        logs = []
        updates = []
        planner._log = lambda message, level="INFO": logs.append((level, message))
        planner.get_plan = lambda task_id: {"task_id": task_id, "project_id": "proj_old"}
        planner.update_plan = lambda task_id, updates_map: (
            updates.append((task_id, updates_map)) or True
        )

        self.assertIsNone(planner.ensure_project_id("task_1", "proj_new"))
        self.assertTrue(any("已将任务" in message for _, message in logs))

        updates.clear()
        logs.clear()
        planner.get_plan = lambda task_id: {"task_id": task_id, "project_id": "proj_same"}
        self.assertIsNone(planner.ensure_project_id("task_1", "proj_same"))
        self.assertEqual(updates, [])
        self.assertEqual(logs, [])

    def test_live_caller_uses_task_planner_contract(self):
        """活调用侧（mixin）契约源码护栏 + F-e 归位方法契约一致性锁定。"""
        live_src = inspect.getsource(ach.AIControllerHelperMixin._get_current_task_id)
        self.assertIn("task_planner.get_task_by_project", live_src,
                      "活契约 _get_current_task_id 必须调用 task_planner.get_task_by_project")
        self.assertNotIn("progress_tracker.get_task_by_project", live_src,
                         "活契约不得再向 ProgressTracker 请求不存在的方法")
        # F-e 归位事实（已测问题交接_20261009 D04）：_get_active_task_id 原在
        # _fast_extract_explicit_spec 死区里，迁移后已成为 AIController 真实类方法。
        # 归位后必须与 mixin 契约同源——同样走 task_planner.get_task_by_project，
        # 且不得再引用 ProgressTracker 上不存在的方法（防归位复活时错接）。
        self.assertTrue(hasattr(ac.AIController, "_get_active_task_id"),
                        "F-e 归位后 _get_active_task_id 应为 AIController 真实类方法")
        active_src = inspect.getsource(ac.AIController._get_active_task_id)
        self.assertIn("task_planner.get_task_by_project", active_src,
                      "归位后的 _get_active_task_id 兜底链必须统一为 task_planner 契约")
        self.assertNotIn("progress_tracker.get_task_by_project", active_src,
                         "归位后的 _get_active_task_id 不得向 ProgressTracker 请求不存在的方法")

    def test_last_resort_resolution_actually_fires(self):
        """活路径运行时实证：兜底链末段 get_task_by_project 真实触发并解析。"""
        planner = _StubPlanner({"task_id": "task_resolved1234"})
        stub = _StubController(planner)
        resolved = ach.AIControllerHelperMixin._get_current_task_id(stub)
        self.assertEqual(resolved, "task_resolved1234",
                         "兜底链末段必须经 task_planner.get_task_by_project 解析出 task_id")
        self.assertEqual(planner.calls, ["proj_target"])
        self.assertEqual(stub.current_task_id, "task_resolved1234")

    def test_dead_zone_archive_and_relocated_methods_use_same_contract(self):
        """F-e 归位后契约统一：活方法 + 死区归档副本都不得错接 progress_tracker。

        事实（已测问题交接_20261009 D04）：`_fast_extract_explicit_spec` 已迁至
        模块级，原死区里的孤儿 def 归位为 AIController 真实类方法，与活区同名者
        移入模块级 `_f_e_dead_zone_archive()`（不可达，仅供溯源）。本用例锁死：
          ① 迁出后 `_fast_extract_explicit_spec` 作用域内不再残留这两个双胞胎
             （若又塞回去 = 死区复发，必红）；
          ② 归位后的活方法 `AIController._get_active_task_id` 走 task_planner 契约；
          ③ 死区归档里的 `_get_current_task_id` 副本也不得引用 progress_tracker
             （防死区复活时错接）。
        """
        src = open(AC_PATH, encoding="utf-8").read()
        tree = ast.parse(src)

        def _nested_names(fn_name):
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name == fn_name:
                    return {c.name for c in ast.walk(node)
                            if isinstance(c, ast.FunctionDef) and c is not node}
            return set()

        # ① 迁移事实：原死区宿主函数内不再残留这两个双胞胎
        fast_nested = _nested_names("_fast_extract_explicit_spec")
        self.assertNotIn("_get_active_task_id", fast_nested,
                         "F-e 归位后 _get_active_task_id 不应再残留在 _fast_extract_explicit_spec 内")
        self.assertNotIn("_get_current_task_id", fast_nested,
                         "F-e 归位后 _get_current_task_id 不应再残留在 _fast_extract_explicit_spec 内")

        # ② 归位活方法契约（与 mixin 同源）
        self.assertTrue(hasattr(ac.AIController, "_get_active_task_id"),
                        "F-e 归位后 _get_active_task_id 应为 AIController 真实类方法")
        active_src = inspect.getsource(ac.AIController._get_active_task_id)
        self.assertIn("task_planner.get_task_by_project", active_src,
                      "归位后的 _get_active_task_id 兜底链应统一为 task_planner 契约")

        # ③ 死区归档副本不得错接（防死区复活时误用）
        archive_src = ""
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "_f_e_dead_zone_archive":
                archive_src = ast.get_source_segment(src, node) or ""
                break
        self.assertTrue(archive_src, "应存在模块级死区归档函数 _f_e_dead_zone_archive")
        self.assertNotIn("progress_tracker.get_task_by_project", archive_src,
                         "死区归档副本不得保留不存在的方法调用")


if __name__ == "__main__":
    unittest.main()
