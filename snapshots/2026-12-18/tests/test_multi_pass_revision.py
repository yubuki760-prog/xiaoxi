"""批A：分层多遍修订管线契约测试（RED 先行，2026-12-03）。

覆盖交接_质量增强路线图 批A 验收点：
- 初稿→结构修→文笔修→连续性修，每遍单一目标（禁止一遍混目标）；
- 修订轮次有上限（参考带 2-3 轮，防无限改写劣化）；
- 雷同度下降（质量为先：雷同度上升的改稿一律弃用）；
- L0 不破（改稿引入新 L0 破线即弃用回退）；
- 协同层入口 generate(task_id,...) 与 create_multi_pass_engine(adaptive=...) 兼容；
- 软约束红线：引擎文案不含硬化指令措辞（必须/每章至少/不少于）。
"""

import re
import unittest
from pathlib import Path

from core.multi_pass_generation_engine import MultiPassGenerationEngine, create_multi_pass_engine


def rep_ratio(text: str) -> float:
    """测试侧独立雷同度口径（重复句占比），防实现自证。"""
    sents = [s.strip() for s in re.split(r"[。！？!?\n]", text or "") if s.strip()]
    if len(sents) < 2:
        return 0.0
    return (len(sents) - len(set(sents))) / len(sents)


class FakeGenerator:
    """单遍基础生成器假件：返回固定内容。"""

    def __init__(self, content: str):
        self.content = content
        self.calls = 0

    def generate_chapter(self, **kwargs):
        self.calls += 1
        return {"success": True, "content": self.content}


REPETITIVE_DRAFT = (
    "他握紧了拳头。他握紧了拳头。他握紧了拳头。"
    "他握紧了拳头。他握紧了拳头。夜色很深。风从窗缝里灌进来。"
)


class RecordingReviser:
    """记录每次改写请求的目标与意见，返回指定内容序列。"""

    def __init__(self, outputs=None, always_new=False):
        self.calls = []
        self._outputs = list(outputs or [])
        self._always_new = always_new
        self._n = 0

    def __call__(self, content, goal, issues, context):
        self.calls.append({"goal": goal, "issues": list(issues), "content": content})
        if self._outputs:
            return self._outputs[min(self._n, len(self._outputs) - 1)]
        if self._always_new:
            self._n += 1
            return f"这是第{self._n}轮改写后的全新句子。情节推进了一步。人物做出了选择。"
        return None


def one_shot_issues():
    """每目标只报一次意见（模拟一轮即收敛的自查）。"""
    seen = set()

    def _check(goal, content, context):
        if goal in seen:
            return []
        seen.add(goal)
        return [f"{goal}层面有可优化点"]

    return _check


def persistent_issues(goal, content, context):
    """永远有意见（用于轮次上限测试）。"""
    return [f"{goal}层面仍有可优化点"]


class TestMultiPassPipeline(unittest.TestCase):
    def _engine(self, content=REPETITIVE_DRAFT, **kw):
        gen = FakeGenerator(content)
        eng = MultiPassGenerationEngine(gen, **kw)
        return gen, eng

    def test_report_mode_is_real_not_stub(self):
        _, eng = self._engine()
        eng.generate_chapter()
        rep = eng.get_pass_report()
        assert rep.get("mode") != "stub"
        assert rep.get("passes") == 4

    def test_four_passes_with_single_goal_each(self):
        reviser = RecordingReviser(always_new=True)
        _, eng = self._engine(reviser=reviser, issue_checker=one_shot_issues())
        eng.generate_chapter()
        rep = eng.get_pass_report()
        goals = [d["goal"] for d in rep["pass_details"]]
        assert goals == ["draft", "structure", "prose", "continuity"]
        for d in rep["pass_details"][1:]:
            assert "goal" in d
            assert "混目标" not in str(d.get("goal", ""))
        assert [c["goal"] for c in reviser.calls] == ["structure", "prose", "continuity"]

    def test_revision_rounds_capped_no_infinite_rewrite(self):
        reviser = RecordingReviser(always_new=True)
        _, eng = self._engine(reviser=reviser, issue_checker=persistent_issues)
        eng.generate_chapter()
        rep = eng.get_pass_report()
        cap = rep["rounds_cap"]
        assert cap >= 2
        assert cap <= 3
        assert rep["rounds_used"] <= cap
        assert len(reviser.calls) <= cap

    def test_adaptive_mode_uses_tighter_cap(self):
        _, eng = self._engine(adaptive=True)
        assert eng.config.max_revision_rounds <= 2
        _, eng2 = self._engine(adaptive=False)
        assert eng2.config.max_revision_rounds >= 3

    def test_repetition_decreases_after_revision(self):
        dedup = [
            "他握紧了拳头。夜色很深。风从窗缝里灌进来。远处传来打更声。灯花爆了一下。他松开了手。",
            "他握紧了拳头。夜色很深。风从窗缝里灌进来。远处传来打更声。灯花爆了一下。他松开了手。门轴轻响。",
            "他握紧了拳头。夜色很深。风从窗缝里灌进来。远处传来打更声。灯花爆了一下。他松开了手。门轴轻响。脚步停在门外。",
        ]
        reviser = RecordingReviser(outputs=dedup)
        _gen, eng = self._engine(reviser=reviser, issue_checker=one_shot_issues())
        result = eng.generate_chapter()
        rep = eng.get_pass_report()
        final = result.get("content", "")
        assert rep_ratio(final) < rep_ratio(REPETITIVE_DRAFT)
        assert rep.get("repetition_trend") == "down"
        assert rep["pass_details"][-1]["repetition_after"] < rep["pass_details"][-1]["repetition_before"] + 1e-09

    def test_l0_breaking_revision_rejected_and_reverted(self):
        def l0_checker(text):
            return ["l0_demo_break"] if "XXBADXX" in text else []

        bad = ["XXBADXX这是改坏的句子。情节推进了一步。人物做出了选择。"]
        reviser = RecordingReviser(outputs=bad)
        _gen, eng = self._engine(reviser=reviser, issue_checker=one_shot_issues(), l0_checker=l0_checker)
        result = eng.generate_chapter()
        final = result.get("content", "")
        assert "XXBADXX" not in final
        assert final == REPETITIVE_DRAFT
        rep = eng.get_pass_report()
        assert rep.get("l0_intact")
        reasons = [str(d.get("reason", "")) for d in rep["pass_details"]]
        assert any("l0" in r for r in reasons)

    def test_repetition_rising_revision_rejected(self):
        worse = ["重复重复重复。重复重复重复。重复重复重复。重复重复重复。"]
        reviser = RecordingReviser(outputs=worse)
        _gen, eng = self._engine(reviser=reviser, issue_checker=one_shot_issues())
        result = eng.generate_chapter()
        assert result.get("content", "") == REPETITIVE_DRAFT
        rep = eng.get_pass_report()
        reasons = [str(d.get("reason", "")) for d in rep["pass_details"]]
        assert any("repetition" in r for r in reasons)

    def test_generate_entry_for_collaboration_layer(self):
        _, eng = self._engine()
        res = eng.generate(
            task_id="t1", chapter_num=1, task_plan={},
            continuation_guide=None, controller=None,
        )
        assert isinstance(res, dict)
        assert res.get("success")
        assert "multi_pass_report" in res

    def test_generate_forwards_controller_to_draft_and_revision(self):
        controller = object()

        class ControllerAwareGenerator(FakeGenerator):
            def __init__(self):
                super().__init__("初稿。")
                self.controllers = []

            def generate_chapter(self, **kwargs):
                self.controllers.append(kwargs.get("controller"))
                return {"success": True, "content": "改写稿。"}

        gen = ControllerAwareGenerator()
        eng = MultiPassGenerationEngine(
            gen,
            issue_checker=one_shot_issues(),
        )
        eng.generate(
            task_id="t1", chapter_num=1, task_plan={},
            continuation_guide=None, controller=controller,
        )
        assert gen.controllers
        assert all(value is controller for value in gen.controllers)

    def test_create_engine_accepts_adaptive_kwarg(self):
        gen = FakeGenerator("一句话。")
        eng = create_multi_pass_engine(gen, adaptive=True, log_callback=None)
        assert isinstance(eng, MultiPassGenerationEngine)
        res = eng.generate_chapter()
        assert res.get("success")

    def test_no_hard_command_wording_in_engine_source(self):
        src = (Path(__file__).resolve().parent.parent / "core" / "multi_pass_generation_engine.py").read_text(encoding="utf-8")
        for word in ("必须", "每章至少", "不少于"):
            assert word not in src, f"引擎文案含硬化指令措辞: {word}"


if __name__ == "__main__":
    unittest.main()
