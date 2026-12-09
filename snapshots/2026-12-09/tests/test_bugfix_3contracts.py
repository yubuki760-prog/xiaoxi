"""3 bug 修复批次回归（先修bug然后再优化）。

bug1  helpers 调 progress_tracker.update_progress 的 kwargs 必须与七参真签名对齐
      （quality_score/quality_status 不在签名内 → TypeError，实测 error.txt 复现）。
bug2  准备度检查：大纲被 AUTO_OUTLINE_AFTER_CREATION=False 故意推迟 ≠ missing，
      禁止经 _backtrack_regen_missing 强制补生成（大纲/分卷重复烧两轮 LLM）。
bug3  SETTING_SUBDIRS 权威名单须含产品子系统真实创建的 5 个 03_设定 子目录
      （card_processing/milestones/事件追踪/社会机制/设定卡片），否则 E_SETTING_JUNK 误报。
"""
import ast
import inspect
import os
import re
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestBug1UpdateProgressSignatureAlignment(unittest.TestCase):
    def test_helpers_call_kwargs_bind_to_seven_param_signature(self):
        from core.progress_tracker import ProgressTracker

        sig = inspect.signature(ProgressTracker.update_progress)
        src = os.path.join(ROOT, "core", "ai_controller_helpers.py")
        with open(src, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        calls = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "update_progress"
        ]
        self.assertTrue(calls, "helpers 内未找到 update_progress 调用点")
        for call in calls:
            kw_names = [k.arg for k in call.keywords if k.arg]
            with self.subTest(kwargs=kw_names):
                try:
                    sig.bind(None, **{name: None for name in kw_names})
                except TypeError as e:
                    self.fail("update_progress 调用点 kwargs 与七参真签名不符: " + str(e))


class TestBug2DeferredOutlineNotMissing(unittest.TestCase):
    def _call_readiness(self, fake, spec, td, **kw):
        import core.ai_controller as m

        return m.AIController._check_readiness_and_backtrack(
            fake, {"task_id": "t"}, spec, td, "prompt", **kw
        )

    def _make_fake(self, calls):
        class Fake:
            def _log(self, msg, level="INFO"):
                pass

            def _auto_generate_outline(self, task_plan, user_prompt):
                calls.append("outline")

            def _expand_inspiration(self, spec, user_prompt):
                calls.append("spec")

        return Fake()

    def test_outline_expected_false_means_deferred_not_missing(self):
        calls = []
        with tempfile.TemporaryDirectory() as td:
            res = self._call_readiness(
                self._make_fake(calls), {"genre": "悬疑"}, td, outline_expected=False
            )
        self.assertNotIn("outline", res.get("missing", []))
        self.assertEqual(calls, [], "大纲被开关推迟时禁止强制补生成")

    def test_outline_expected_true_keeps_missing_detection(self):
        calls = []
        with tempfile.TemporaryDirectory() as td:
            res = self._call_readiness(
                self._make_fake(calls), {"genre": "悬疑"}, td, outline_expected=True
            )
        self.assertIn("outline", res.get("missing", []))
        self.assertEqual(calls, ["outline"])

    def test_finalize_call_site_passes_outline_expected(self):
        # Task11：实现已迁入创建应用服务；结构断言跟随唯一实现，不接受委托空壳冒充。
        src = os.path.join(ROOT, "core", "project_creation_service.py")
        with open(src, encoding="utf-8") as f:
            text = f.read()
        pattern = re.compile(
            r"self\.ports\._check_readiness_and_backtrack\(\s*task_plan,\s*spec,\s*real_project_dir,\s*original_prompt,\s*outline_expected=auto_outline,?\s*\)"
        )
        self.assertTrue(
            pattern.search(text),
            "post_create_finalize 调用准备度检查时必须传 outline_expected=auto_outline",
        )


class TestBug3SettingSubdirsComplete(unittest.TestCase):
    def test_product_subsystem_dirs_registered(self):
        from core.project_layout import SETTING_SUBDIRS

        for name in ("card_processing", "milestones", "事件追踪", "社会机制", "设定卡片"):
            with self.subTest(subdir=name):
                self.assertIn(name, SETTING_SUBDIRS)

    def test_no_duplicates_in_setting_subdirs(self):
        from core.project_layout import SETTING_SUBDIRS

        self.assertEqual(len(SETTING_SUBDIRS), len(set(SETTING_SUBDIRS)))


if __name__ == "__main__":
    unittest.main()
