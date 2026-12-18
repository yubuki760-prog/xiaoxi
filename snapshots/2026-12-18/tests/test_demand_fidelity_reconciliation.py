"""需求漂移批3（问题7）：全书字数对账报告——只报告不动刀。

红线（交接 §2 问题7）：
- 对账报告只报告不动刀：不砍字不凑字（质量为先红线），无任何自动改写正文的动作；
- 偏差分级参考带：|偏差|≤15% 静默 / 15-30% 提示 / >30% 用户三选一裁决；
- 措辞三段句式（意图 + 参考带 + 容忍豁免），数字=参考带非达标线；
- 兜底显式标注不伪装正常（目标缺失 → unavailable 显式标注）。
"""
from __future__ import annotations

import inspect
import os


class TestReconciliationLevels:
    """偏差分级：静默 / 提示 / 裁决三档。"""

    def test_deviation_35pct_triggers_decision_with_three_options(self):
        from core.word_count_reconciliation import build_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=65000)
        assert report["level"] == "decision"
        options = report.get("options") or []
        assert len(options) == 3
        joined = "|".join(str(o) for o in options)
        assert "接受现状" in joined
        assert "调整后续章节预期" in joined
        assert "重组结构" in joined

    def test_deviation_35pct_message_is_three_segment_wording(self):
        from core.word_count_reconciliation import build_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=65000)
        message = str(report.get("message") or "")
        assert "意图：" in message
        assert "参考带：" in message
        assert "容忍豁免：" in message

    def test_deviation_within_15pct_is_silent(self):
        from core.word_count_reconciliation import build_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=92000)
        assert report["level"] == "silent"
        assert not report.get("options")

    def test_deviation_15_to_30pct_is_notice_without_options(self):
        from core.word_count_reconciliation import build_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=78000)
        assert report["level"] == "notice"
        assert not report.get("options")

    def test_deviation_direction_recorded(self):
        from core.word_count_reconciliation import build_reconciliation_report

        under = build_reconciliation_report(total_target=100000, actual_words=65000)
        over = build_reconciliation_report(total_target=100000, actual_words=140000)
        assert under.get("direction") in ("under", "偏少")
        assert over.get("direction") in ("over", "偏多")


class TestReportOnlyNoRewrite:
    """红线②：只报告不动刀——模块无改写能力、报告无改写指令。"""

    def test_build_signature_takes_only_two_numbers(self):
        from core.word_count_reconciliation import build_reconciliation_report

        params = list(inspect.signature(build_reconciliation_report).parameters)
        assert params == ["total_target", "actual_words"]

    def test_report_contains_no_rewrite_command_keys(self):
        from core.word_count_reconciliation import build_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=65000)
        forbidden = {"rewrite", "append_text", "trim", "pad", "rewrite_action", "action"}
        assert not (forbidden & set(report.keys()))

    def test_module_has_no_chapter_write_capability(self):
        import core.word_count_reconciliation as mod

        source = inspect.getsource(mod)
        assert "chapter_generator" not in source
        assert "open(" not in source or "save_reconciliation_report" in source
        # 写盘能力仅限 save_reconciliation_report 落报告文件，不得触碰章节正文
        assert "02_章节" not in source


class TestUnavailableFallback:
    """兜底显式标注不伪装正常。"""

    def test_missing_target_is_unavailable(self):
        from core.word_count_reconciliation import build_reconciliation_report

        for bad in (0, None, -1):
            report = build_reconciliation_report(total_target=bad, actual_words=50000)
            assert report["level"] == "unavailable"
            assert "unavailable" in str(report.get("marker") or report.get("message") or "").lower() or report.get(
                "explicit_fallback"
            )


class TestCollectActualWords:
    """实际字数=磁盘已落盘正文 len 求和（与全链路 len(content) 同口径）。"""

    def test_empty_dir_returns_zero(self, tmp_path):
        from core.word_count_reconciliation import collect_actual_words

        assert collect_actual_words(str(tmp_path)) == 0

    def test_collects_written_chapters(self, tmp_path):
        from core.word_count_reconciliation import collect_actual_words

        for num, size in ((1, 100), (2, 200)):
            chap_dir = tmp_path / "02_章节" / f"第{num:03d}章"
            chap_dir.mkdir(parents=True)
            (chap_dir / f"第{num:03d}章.txt").write_text("甲" * size, encoding="utf-8")
        assert collect_actual_words(str(tmp_path)) == 300


class TestSaveReport:
    """报告落 test_output/（或指定目录），不写回受保护文件。"""

    def test_save_report_returns_path(self, tmp_path):
        from core.word_count_reconciliation import build_reconciliation_report, save_reconciliation_report

        report = build_reconciliation_report(total_target=100000, actual_words=65000)
        out = save_reconciliation_report(report, out_dir=str(tmp_path))
        assert out and os.path.isfile(out)


class TestHookWiring:
    """收尾钩子接线守卫：全书完成时对账被触发（只报告不动刀）。"""

    def test_book_completed_accepts_task_plan(self):
        from core.ai_controller_helpers import AIControllerHelperMixin

        params = inspect.signature(AIControllerHelperMixin._bf_book_completed).parameters
        assert "task_plan" in params

    def test_reconciliation_hook_method_exists(self):
        from core.ai_controller_helpers import AIControllerHelperMixin

        assert hasattr(AIControllerHelperMixin, "_bf_word_count_reconciliation")
