"""六件套落盘工程目录解析回归（50w批5 修复①②契约）。

契约：
1. 六件套落盘工程目录权威 = generation_res["filepath"] 上溯（含 02_章节 的祖先目录），
   task_plan["project_dir"] 仅作回退；两者错位时以正文工程为准并回填 task_plan["project_dir"]。
2. 六件套失败路径留痕契约（修复②）：「有正文但工程目录不可解析」（84da 型静默不落）
   与「落盘异常」必须经 core.fallback_trace.note_quiet_fallback 留痕；
   「盘上无正文」是上游正文缺失（生成侧已 WARN），仅项目日志告警，不进兜底通道。

被测：core/ai_controller_helpers.py::_gcb_generate_and_inspect 六件套批量事务块
（chapter_generator 打桩零 LLM，ChapterPersistenceSubscriber 走真实现）。
"""
import os
import sys
import tempfile
import unittest

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.ai_controller_helpers import AIControllerHelperMixin  # noqa: E402

_SIXPIECE_NAMES = {"前情叙述.txt", "批注笔记.md", "质检报告.md"}


class _StubGen:
    def __init__(self, res):
        self._res = res

    def generate_chapter(self, **kwargs):
        return dict(self._res)


class _StubInspector:
    def inspect_chapter(self, **kwargs):
        return {"passed": True, "score": 82.0, "overall_score": 82.0,
                "issues": [], "suggestions": [], "scores": {}, "checks": {}}


class _StubProgress:
    def __init__(self):
        self.calls = []

    def update_progress(self, **kwargs):
        self.calls.append(kwargs)


class _StubErrorHandler:
    def record_error(self, **kwargs):
        return "err-stub"


class _FakeCtrl(AIControllerHelperMixin):
    """最小宿主：只提供 _gcb_generate_and_inspect 真实依赖，章节生成打桩。"""

    def __init__(self, gen_res):
        self.chapter_generator = _StubGen(gen_res)
        self.quality_inspector = _StubInspector()
        self.progress_tracker = _StubProgress()
        self.error_handler = _StubErrorHandler()
        self.outline_manager = None
        self.log_callback = lambda *a, **k: None
        self.current_project_dir_path = None
        self.current_project_dir = None

    def _first_nonempty_file(self, directory):
        try:
            for name in sorted(os.listdir(directory)):
                p = os.path.join(directory, name)
                if os.path.isfile(p) and os.path.getsize(p) > 0:
                    return p
        except OSError:
            return ""
        return ""


def _make_project(base, name):
    proj = os.path.join(base, name)
    chap_dir = os.path.join(proj, "02_章节", "第001章")
    os.makedirs(chap_dir, exist_ok=True)
    body = os.path.join(chap_dir, "正文.md")
    with open(body, "w", encoding="utf-8") as f:
        f.write("测试正文内容，用于六件套落盘契约验证。" * 5)
    return proj, body


def _sixpiece_files(proj):
    found = []
    for root, _dirs, files in os.walk(proj):
        for f in files:
            if f in _SIXPIECE_NAMES:
                found.append(os.path.join(root, f))
    return found


class TestSixpieceProjectDir(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = self._tmp.name
        self.proj, self.body = _make_project(self.base, "projA")

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, task_plan):
        gen_res = {"success": True, "filepath": self.body, "summary": "本章梗概",
                   "title": "第1章 风起", "setting_hits": [], "foreshadow_hits": [],
                   "outgoing_foreshadow": [], "annotations": [],
                   "quality_passed": True, "quality_score": 82.0}
        ctrl = _FakeCtrl(gen_res)
        # 夹具预置了旧正文；明确按用户要求重写，验证的是六件套而非旧稿保护。
        return ctrl._gcb_generate_and_inspect(
            "task-1", 1, task_plan, explicit_rewrite=True,
        )

    def test_a_plan_dir_correct_sixpiece_lands(self):
        """Case A：plan.project_dir 正确时六件套必须落盘（当前接线实证）。"""
        self._run({"project_dir": self.proj, "total_chapters": 3})
        self.assertGreaterEqual(len(_sixpiece_files(self.proj)), 3,
                                "Case A：plan 正确时六件套（前情/批注/质检）应全部落盘")

    def test_b1_no_plan_dir_sixpiece_lands_in_filepath_project(self):
        """Case B1：plan 缺 project_dir 时，六件套应落 filepath 上溯工程。"""
        self._run({"total_chapters": 3})
        self.assertGreaterEqual(len(_sixpiece_files(self.proj)), 1,
                                "Case B1：plan 无 project_dir 时六件套应落正文工程（filepath 上溯）")

    def test_b2_plan_dir_mismatch_prefers_filepath_and_backfills(self):
        """Case B2：plan.project_dir 与正文工程错位 → 以正文工程为准 + 回填。"""
        other = os.path.join(self.base, "projB")
        os.makedirs(other, exist_ok=True)
        task_plan = {"project_dir": other, "total_chapters": 3}
        self._run(task_plan)
        self.assertGreaterEqual(len(_sixpiece_files(self.proj)), 1,
                                "Case B2：错位时六件套应落正文工程")
        self.assertEqual(os.path.abspath(task_plan.get("project_dir", "")),
                         os.path.abspath(self.proj),
                         "Case B2：task_plan.project_dir 应回填为正文工程")

    def _run_with_note_recorder(self, gen_res, task_plan):
        """打桩 note_quiet_fallback 为记录器（不触发 conftest 兜底监工），返回记录列表。"""
        import core.fallback_trace as ft
        recorded = []
        orig = ft.note_quiet_fallback

        def _fake(context, exc=None, **kwargs):
            recorded.append((context, exc, kwargs))

        ft.note_quiet_fallback = _fake
        try:
            ctrl = _FakeCtrl(gen_res)
            ctrl._gcb_generate_and_inspect("task-1", 1, task_plan)
        finally:
            ft.note_quiet_fallback = orig
        return recorded

    @pytest.mark.allow_quiet_fallback(reason="验证六件套失败路径 fallback_trace 留痕契约（修复②）")
    def test_c1_no_proj_dir_with_content_leaves_fallback_trace(self):
        """Case C1：有正文但工程目录不可解析（84da 型静默不落）→ 必须留痕。"""
        orphan_dir = os.path.join(self.base, "orphan_chap")
        os.makedirs(orphan_dir, exist_ok=True)
        orphan_body = os.path.join(orphan_dir, "正文.md")
        with open(orphan_body, "w", encoding="utf-8") as f:
            f.write("游离正文，不位于 02_章节 结构下。" * 5)
        gen_res = {"success": True, "summary": "", "filepath": orphan_body}
        recorded = self._run_with_note_recorder(gen_res, {"total_chapters": 3})
        self.assertGreaterEqual(len(recorded), 1,
                                "Case C1：有正文无工程目录 = 六件套无处可落，必须 note_quiet_fallback 留痕")

    def test_c2_empty_content_skips_fallback_channel(self):
        """Case C2：盘上无正文（上游正文缺失已告警）→ 仅项目日志，不进兜底通道。"""
        gen_res = {"success": True, "summary": "",
                   "filepath": os.path.join(self.base, "不存在工程", "正文.md")}
        recorded = self._run_with_note_recorder(gen_res, {"total_chapters": 3})
        self.assertEqual(len(recorded), 0,
                         "Case C2：空正文场景禁止进兜底通道（正文缺失由生成侧 WARN 负责）")

    def test_d_resolve_project_dir_from_filepath(self):
        """单元：filepath 上溯解析（02_章节 的祖先 = 工程根）。"""
        try:
            from core.ai_controller_helpers import _resolve_project_dir_from_filepath as fn
        except ImportError:
            self.fail("RED：_resolve_project_dir_from_filepath 未实现")
        self.assertEqual(fn(self.body), os.path.abspath(self.proj))
        self.assertEqual(fn(os.path.join(self.base, "无此文件.md")), "")


if __name__ == "__main__":
    unittest.main()
