"""
开篇引擎全链路接入测试（V20.6-OPENING-ARCH 恢复接入）
=====================================================
覆盖两条生成路径的开篇逻辑：
  路径A（主）：剧情弧连续生成 → 智能分章（PlotArcGenerator + SmartChapterSplitter）
  路径B（备用/重写）：单章生成（ChapterGenerator）

铁律：任何用例进入兜底（note_quiet_fallback）即测试失败，
      除非显式标注 @pytest.mark.allow_quiet_fallback(reason="...")。
"""
import pytest

from core.chapter_generator import ChapterGenerator


def _gen() -> ChapterGenerator:
    """所有依赖可选，直接构造即可。"""
    return ChapterGenerator()


def _plan(**overrides):
    plan = {"genre": "玄幻", "style": "自然流畅", "words_per_chapter": 2000}
    plan.update(overrides)
    return plan


class TestChapterGeneratorOpening:
    """路径B：单章生成（备用/重写路径）的开篇引擎接入。"""

    def test_chapter1_fixed_no_prior_text_and_no_self_summary(self):
        """首章必须返回固定开篇文案（含反回指指令），重写时不得读到自身摘要。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=1,
            task_plan=_plan(),
            context={"previous_summaries": [{"chapter": 1, "summary": "第一章自身脏摘要"}]},
            chapter_outline={"title": "第1章", "summary": "主角觉醒"},
        )
        assert "无任何前情" in prompt
        assert "回指" in prompt, "固定文案必须包含反回指指令"
        assert "第一章自身脏摘要" not in prompt, "重写首章时不得把自身摘要当前情"

    def test_chapter2_still_sees_chapter1_summary(self):
        """第二章必须仍能看到第一章摘要（防矫枉过正）。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=2,
            task_plan=_plan(),
            context={"previous_summaries": [{
                "chapter": 1, "summary": "第一章摘要内容",
                "summary_status": "actual_chapter_summary",
            }]},
            chapter_outline={"title": "第2章", "summary": "继续冒险"},
        )
        assert "第一章摘要内容" in prompt

    def test_chapter1_excludes_own_and_future_summaries(self):
        """消费端过滤：严格前情 = 章节号 < 当前章；自身与未来摘要都不得出现。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=1,
            task_plan=_plan(),
            context={"previous_summaries": [
                {"chapter": 1, "summary": "自身摘要不应出现"},
                {"chapter": 2, "summary": "未来摘要不应出现"},
            ]},
            chapter_outline={"title": "第1章", "summary": "主角觉醒"},
        )
        assert "自身摘要不应出现" not in prompt
        assert "未来摘要不应出现" not in prompt

    def test_chapter1_default_opening_templates_are_not_injected(self):
        """2026-12-06：强钩子/五段式/留存模板不再默认注入，但核心大纲仍在。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=1, task_plan=_plan(), context={},
            chapter_outline={"title": "第1章", "summary": "主角觉醒"},
        )
        assert "V20.6 开篇五大铁律" not in prompt
        assert "开篇详细指导" not in prompt
        assert "【本章核心大纲】" in prompt

    def test_chapter50_no_opening_blocks(self):
        """非开篇章节不得注入铁律与开篇详细指导。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=50, task_plan=_plan(), context={},
            chapter_outline={"title": "第50章", "summary": "决战"},
        )
        assert "V20.6 开篇五大铁律" not in prompt
        assert "开篇详细指导" not in prompt

    def test_chapter1_skips_character_development_track(self):
        """首章没有历史，【角色近期发展轨迹】必须旁路（第三条伪前文通道）。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=1, task_plan=_plan(),
            context={"character_developments": "第1章: 轨迹脏数据", "previous_summaries": []},
            chapter_outline={"title": "第1章", "summary": "主角觉醒"},
        )
        assert "角色近期发展轨迹" not in prompt
        assert "轨迹脏数据" not in prompt

    def test_chapter2_shows_character_development_track(self):
        """第二章必须仍能看到角色发展轨迹（防矫枉过正）。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=2, task_plan=_plan(),
            context={
                "character_developments": "第1章: 主角觉醒血脉",
                "previous_summaries": [{"chapter": 1, "summary": "s"}],
            },
            chapter_outline={"title": "第2章", "summary": "x"},
        )
        assert "角色近期发展轨迹" in prompt
        assert "主角觉醒血脉" in prompt

    def test_empty_outline_chapter1_still_gets_no_prior_context_guard(self):
        """空大纲高危路径仍保留首章反回指与无大纲说明，不恢复默认开篇模板。"""
        prompt = _gen()._build_chapter_prompt(
            chapter_num=1, task_plan=_plan(), context={}, chapter_outline={},
        )
        assert "V20.6 开篇五大铁律" not in prompt
        assert "无任何前情" in prompt
        assert "无详细大纲" in prompt

    def test_quality_check_prompt_chapter1_fixed_no_prior(self):
        """质检提示词同修：质检侧同样不得出现伪前文。"""
        qp = _gen()._build_quality_check_prompt(
            content="测试正文" * 50,
            chapter_num=1,
            task_plan=_plan(),
            context={"previous_summaries": [{"chapter": 1, "summary": "质检侧脏摘要"}]},
        )
        assert "无任何前情" in qp
        assert "质检侧脏摘要" not in qp

    def test_memory_fact_snapshot_skips_current_and_future_chapters(self, tmp_path):
        snapshot = tmp_path / "facts.json"
        snapshot.write_text(
            '{"schema_version": 1, "chapter": 2, "accepted_hash": "hash", '
            '"facts": {"timeline_events": [{"event": "不应成为本章既成事实"}]}}',
            encoding="utf-8",
        )
        generator = _gen()

        state = generator._collect_memory_state({
            "previous_summaries": [
                {"chapter": 2, "summary": "当前章摘要", "facts_snapshot_path": str(snapshot)},
                {"chapter": 3, "summary": "未来章摘要", "facts_snapshot_path": str(snapshot)},
            ],
        }, chapter_num=2)

        assert state == {}

    def test_memory_fact_snapshot_keeps_strict_prior_chapter(self, tmp_path):
        snapshot = tmp_path / "facts.json"
        snapshot.write_text(
            '{"schema_version": 1, "chapter": 1, "accepted_hash": "hash", '
            '"facts": {"timeline_events": [{"event": "第一章事实"}]}}',
            encoding="utf-8",
        )
        generator = _gen()

        state = generator._collect_memory_state({
            "previous_summaries": [
                {"chapter": 1, "summary": "第一章摘要", "facts_snapshot_path": str(snapshot)},
            ],
        }, chapter_num=2)

        assert state["facts"][0] == "第一章摘要"
        assert any("第一章事实" in line for line in state["facts"][1:])

    @pytest.mark.allow_quiet_fallback(reason="故障注入：验证开篇引擎异常时静默降级且留痕，不影响正文提示词组装")
    def test_engine_fault_degrades_quietly(self, monkeypatch):
        """开篇引擎整体故障 → 提示词仍完整组装，铁律降级缺席，不崩溃、留痕。"""
        from core.opening_chapter_engine import get_opening_chapter_engine

        engine = get_opening_chapter_engine()
        cls = type(engine)

        def boom(*args, **kwargs):
            message = "injected opening-engine fault"
            raise RuntimeError(message)

        monkeypatch.setattr(cls, "build_opening_iron_rules", boom)
        monkeypatch.setattr(cls, "build_opening_guidance", boom)
        monkeypatch.setattr(cls, "build_hook_enhancement_guidance", boom)
        monkeypatch.setattr(cls, "build_retention_guidance", boom)

        prompt = _gen()._build_chapter_prompt(
            chapter_num=1, task_plan=_plan(), context={},
            chapter_outline={"title": "第1章", "summary": "主角觉醒"},
        )
        assert "【本章核心大纲】" in prompt, "引擎故障不得影响提示词主体组装"
        assert "V20.6 开篇五大铁律" not in prompt, "铁律应降级缺席"
