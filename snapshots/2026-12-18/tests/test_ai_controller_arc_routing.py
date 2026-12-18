"""
===============================================================================
阶段4 RED 测试：ai_controller 主路径切剧情弧（V21.0-ARC-ROUTING）
===============================================================================
背景根因：剧情弧整条路径代码完整存在（PlotArcGenerator + SmartChapterSplitter），
但 ai_controller 初始化后从不调用——备份恢复把弧路径断开，主路径仍跑单章循环。

本文件约束（TDD 红灯契约）：
1. ARC_GENERATION_ENABLED 配置存在且默认开启（配置层，非临时开关）
2. _generate_chapters_by_arc / _should_generate_by_arc 弧主路径存在
3. _post_chapter_success / _batch_finalize 共用收口存在
   （单章循环与弧路径共用同一份章后处理/批次汇总，杜绝双份逻辑漂移）
4. 路由在 _generate_chapters_batch 最根源漏斗接入：
   弧可用时走弧路径（覆盖全部 6 个调用点），单章循环不执行
5. 三不固定·不固定章节数：落盘章数由 SmartChapterSplitter 实际拆分决定，
   请求 1 章而弧拆 3 章时落 3 章；章号连续、起于请求起点
6. 降级契约：弧异常 → note_quiet_fallback 留痕（进入兜底算测试失败，
   必须 allow_quiet_fallback 显式标记）→ 无递归降级单章（弧只调一次）
7. 显式配置/重写模式走单章：ARC_GENERATION_ENABLED=False、force_overwrite=True
   是配置行为而非兜底，禁止留痕（否则护栏令测试失败）
"""
import pytest
from unittest.mock import MagicMock, patch

from core.ai_controller import AIController
from core.plot_arc_generator import PlotArcResult


# =====================================================================
# 测试脚手架：绕过重型 __init__（1117~1500 行引擎装载），只挂最小依赖
# =====================================================================

class FakePlotArcGenerator:
    """弧生成器假件：from_outline_manager 固定返回，generate_plot_arc 可编程。"""

    def __init__(self, arcs=None, chapters=None, raise_exc=None):
        self._arcs = arcs if arcs is not None else [
            {"summary": "弧A", "key_events": ["事件1"], "chapter_span": [1, 2]},
        ]
        self._chapters = chapters if chapters is not None else ["甲" * 120]
        self._raise_exc = raise_exc
        self.generate_calls = []

    def from_outline_manager(self, outline, volume_num=1):
        return [dict(a) for a in self._arcs]

    def generate_plot_arc(self, task_plan, arc_outline, start_chapter_num=1,
                          target_total_words=None, previous_context=""):
        self.generate_calls.append({
            "arc": arc_outline,
            "start": start_chapter_num,
            "previous_context": previous_context,
        })
        if self._raise_exc is not None:
            raise self._raise_exc
        splits = []
        for i, c in enumerate(self._chapters):
            splits.append({
                "chapter_num": start_chapter_num + i,
                "start_pos": 0,
                "end_pos": len(c),
                "word_count": len(c),
                "end_type": "hook",
                "has_hook": True,
            })
        return PlotArcResult(
            success=True,
            content="\n\n".join(self._chapters),
            word_count=sum(len(c) for c in self._chapters),
            quality_score=88.0,
            chapters=list(self._chapters),
            chapter_splits=splits,
        )


SINGLE_CHAPTER_GEN_RES = {
    "success": True,
    "content": "单章" * 80,
    "word_count": 160,
    "quality_score": 85,
    "chapter_num": 1,
    "summary": "单章摘要",
    "filepath": "fake/第001章.txt",
    "context": {},
    "critic_result": {"passed": True, "score": 85},
    "quality_details": {"passed": True, "score": 85},
}


def make_controller(fake_arc=None):
    ctrl = AIController.__new__(AIController)
    ctrl._log = lambda *a, **k: None

    # 剧情弧生成器（被测核心）
    ctrl.plot_arc_generator = fake_arc if fake_arc is not None else FakePlotArcGenerator()

    # 大纲（弧列表来源）
    ctrl.outline_manager = MagicMock()
    ctrl.outline_manager.get_outline.return_value = {
        "task_id": "t1",
        "chapters": [
            {"chapter_num": 1, "title": "起", "summary": "开局", "key_events": ["事件1"]},
            {"chapter_num": 2, "title": "承", "summary": "推进", "key_events": ["事件2"]},
        ],
    }

    # 章节生成器（落盘/质检/单章生成）
    ctrl.chapter_generator = MagicMock()
    ctrl.chapter_generator._safe_save_chapter.return_value = {
        "filepath": "fake_proj/02_章节/第001章/第001章.txt",
        "success": True,
    }
    ctrl.chapter_generator._ai_quality_check.return_value = {"passed": True, "score": 88}
    ctrl.chapter_generator.generate_chapter.return_value = dict(SINGLE_CHAPTER_GEN_RES)
    ctrl.chapter_generator._ensure_card_processor.return_value = None
    ctrl.chapter_generator._card_processor = None

    # 单章路径的增强器置 None → 走 chapter_generator.generate_chapter
    ctrl.chapter_enhancer = None

    # 状态/进度/杂项
    ctrl._load_state_files = MagicMock(return_value={
        "character": {"id": "t1"}, "world": {"id": "t1"},
        "conflict": {}, "thinking_log": [],
    })
    ctrl._save_state_files = MagicMock()
    ctrl._ensure_world_start_time = lambda new_world, old_world: new_world
    ctrl._append_thinking_log = MagicMock()
    ctrl._llm_audit_setting_coverage = MagicMock()
    ctrl._run_health_check = MagicMock(return_value={"success": True})
    ctrl._build_chapter_prompt = MagicMock(return_value="PROMPT")
    ctrl._set_task_status = MagicMock()
    ctrl._set_creation_allowed = MagicMock()
    ctrl._chapter_exists = MagicMock(return_value=False)
    ctrl.error_handler = MagicMock()
    ctrl.progress_tracker = MagicMock()
    ctrl.interruption_handler = MagicMock()
    ctrl.interruption_handler.is_active.return_value = False
    return ctrl


TASK_PLAN = {
    "task_id": "t1",
    "project_id": "t1",
    "project_dir": "fake_proj",
    "total_chapters": 6,
    # 路由夹具不重复测试授权门禁；真实拒绝/合法状态转换见 test_writing_authorization。
    "writing_authorization": {
        "source": "user_write_request",
        "run_id": "",
        "granted_at": "2026-12-09T00:00:00",
        "scope": "current_outline_and_requested_chapters",
    },
}


@pytest.fixture()
def clean_event_bus():
    """隔离事件总线与 CAS，避免真实持久化副作用。"""
    with patch("core.enhanced_event_bus.get_enhanced_event_bus", return_value=MagicMock()), \
         patch("core.coherence_audit_scheduler.get_coherence_audit_scheduler", return_value=MagicMock()):
        yield


# =====================================================================
# 1. 配置契约
# =====================================================================

def test_arc_generation_enabled_config_default_true():
    """ARC_GENERATION_ENABLED 是常驻配置项且默认开启（弧为默认主路径）。"""
    import core.config as config
    assert getattr(config, "ARC_GENERATION_ENABLED", None) is True, \
        "config.py 必须提供 ARC_GENERATION_ENABLED 且默认 True"


# =====================================================================
# 2. 方法存在性（共用收口抽取 + 弧主路径）
# =====================================================================

def test_arc_and_shared_finalize_methods_exist():
    """弧主路径 + 共用收口方法必须全部存在且可调用。"""
    for name in ("_generate_chapters_by_arc", "_should_generate_by_arc",
                 "_post_chapter_success", "_batch_finalize"):
        assert callable(getattr(AIController, name, None)), \
            f"AIController 缺少共用收口/弧主路径方法 {name}"


# =====================================================================
# 3. 路由：弧为默认主路径（最根源漏斗 _generate_chapters_batch）
# =====================================================================

def test_batch_routes_to_arc_when_available(clean_event_bus, tmp_path):
    """弧可用时 _generate_chapters_batch 必须走弧路径，单章循环不执行。"""
    fake_arc = FakePlotArcGenerator(arcs=[{"summary": "弧A", "key_events": ["e"], "chapter_span": [1, 2]}],
                                    chapters=["甲" * 120])
    ctrl = make_controller(fake_arc)

    result = ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 1, 1)

    assert fake_arc.generate_calls, "弧可用时必须调用 generate_plot_arc"
    ctrl.chapter_generator.generate_chapter.assert_not_called(), \
        "弧路径成功时不允许回退单章循环"
    ctrl.chapter_generator._safe_save_chapter.assert_called_once(), \
        "弧产出必须经 _safe_save_chapter 落盘"
    # 返回契约与单章路径同构
    assert result["action"] == "chat"
    assert result["task_id"] == "t1"
    assert result["status"] in ("in_progress", "completed")


# =====================================================================
# 4. 三不固定·不固定章节数（灵活性红线）
# =====================================================================

def test_arc_chapter_count_follows_splitter_flexibility(clean_event_bus, tmp_path):
    """请求区间 [1,3] 内弧拆 3 章 → 全落（区间内章数由实际内容切分决定，不许砍少）。

    契约变更（2026-12-03 F9）：落盘严格限定请求区间，区间外超产章节跳过
    （见 tests/test_arc_range_guard.py）；区间内灵活性红线不变。
    """
    fake_arc = FakePlotArcGenerator(
        arcs=[{"summary": "弧A", "key_events": ["e"], "chapter_span": [1, 3]}],
        chapters=["甲" * 120, "乙" * 130, "丙" * 110],
    )
    ctrl = make_controller(fake_arc)

    ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 1, 3)

    save_calls = ctrl.chapter_generator._safe_save_chapter.call_args_list
    saved_nums = [c.args[1] for c in save_calls]
    assert saved_nums == [1, 2, 3], f"区间内必须按切分结果落盘 3 章（连续章号），实际 {saved_nums}"
    # 逐章走共用章后收口（进度推进 N 次）
    assert ctrl.progress_tracker.update_progress.call_count == 3


def test_arc_chapter_numbers_start_from_request_chapter(clean_event_bus, tmp_path):
    """请求 [5,7] 起 → 章号从 5 连续编号（chapter_splits 为唯一编号来源）。

    契约变更（2026-12-03 F9）：请求区间外章节不落盘；区间内章号连续性红线不变。
    """
    fake_arc = FakePlotArcGenerator(
        arcs=[{"summary": "弧B", "key_events": ["e"], "chapter_span": [5, 6]}],
        chapters=["甲" * 120, "乙" * 130],
    )
    ctrl = make_controller(fake_arc)

    ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 5, 7)

    assert fake_arc.generate_calls[0]["start"] == 5
    save_calls = ctrl.chapter_generator._safe_save_chapter.call_args_list
    saved_nums = [c.args[1] for c in save_calls]
    assert saved_nums == [5, 6], f"章号必须自请求起点连续，实际 {saved_nums}"


# =====================================================================
# 5. 共用收口 _post_chapter_success 行为
# =====================================================================

def test_post_chapter_success_writes_state_and_progress(clean_event_bus):
    """章后收口：状态落盘 + 进度推进 + 返回 results 条目（单章/弧共用同一份）。"""
    ctrl = make_controller()
    gen_res = {
        "success": True,
        "content": "正文" * 60,
        "summary": "摘要",
        "filepath": "fake/第003章.txt",
        "context": {},
        "quality_details": {"passed": True, "score": 88},
    }
    inspection = {"passed": True, "score": 88, "new_role_state": {"id": "t1"},
                  "new_world_state": {"id": "t1"}}

    entry = ctrl._post_chapter_success(TASK_PLAN, 3, gen_res, inspection,
                                       "PROMPT", {"id": "t1"}, {"id": "t1"}, 88)

    assert entry == {"chapter": 3, "success": True, "final_score": 88}
    ctrl._save_state_files.assert_called_once()
    ctrl.progress_tracker.update_progress.assert_called_once()
    assert ctrl.progress_tracker.update_progress.call_args.kwargs.get("success") is True


# =====================================================================
# 6. 降级契约：留痕 + 无递归（进入兜底算测试失败，必须显式标记）
# =====================================================================

@pytest.mark.allow_quiet_fallback(reason="验证弧生成异常的降级路径：留痕 + 无递归转单章（预期触发留痕）")
def test_arc_failure_falls_back_with_trace_no_recursion(clean_event_bus, tmp_path):
    """弧异常 → note_quiet_fallback 留痕 → 降级单章循环；弧仅调用一次（无递归）。"""
    import core.fallback_trace as fallback_trace
    fake_arc = FakePlotArcGenerator(
        arcs=[{"summary": "弧A", "key_events": ["e"], "chapter_span": [1, 2]}],
        raise_exc=RuntimeError("LLM 弧生成炸了"),
    )
    ctrl = make_controller(fake_arc)

    records = []
    original_note = fallback_trace.note_quiet_fallback

    def spy_note(context, exc=None, *, hint=""):
        records.append({"context": str(context), "hint": str(hint)})
        return original_note(context, exc, hint=hint)

    with patch.object(fallback_trace, "note_quiet_fallback", spy_note):
        result = ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 1, 1)

    assert records, "弧失败降级单章必须 note_quiet_fallback 留痕"
    assert any("arc" in r["context"].lower() for r in records), \
        f"留痕 context 应标识弧路径来源，实际 {records}"
    assert len(fake_arc.generate_calls) == 1, "降级禁止递归回弧路径（弧只调一次）"
    ctrl.chapter_generator.generate_chapter.assert_called(), \
        "降级后必须走单章循环补齐章节"
    assert result["task_id"] == "t1"


# =====================================================================
# 7. 显式配置/重写模式：走单章且禁止留痕（配置行为 ≠ 兜底）
# =====================================================================

def test_arc_disabled_uses_single_chapter_path(clean_event_bus, tmp_path):
    """ARC_GENERATION_ENABLED=False → 显式走单章，不触发任何兜底留痕。"""
    import core.config as config
    fake_arc = FakePlotArcGenerator()
    ctrl = make_controller(fake_arc)

    with patch.object(config, "ARC_GENERATION_ENABLED", False):
        result = ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 1, 1)

    assert fake_arc.generate_calls == [], "配置关闭时禁止调用弧生成"
    ctrl.chapter_generator.generate_chapter.assert_called_once()
    assert result["task_id"] == "t1"


def test_force_overwrite_uses_single_chapter_path(clean_event_bus, tmp_path):
    """force_overwrite=True（重写/备份模式）→ 走单章精确控制，禁止留痕。"""
    fake_arc = FakePlotArcGenerator()
    ctrl = make_controller(fake_arc)

    ctrl._generate_chapters_batch({**TASK_PLAN, "project_dir": str(tmp_path)}, 1, 1, force_overwrite=True)

    assert fake_arc.generate_calls == [], "重写模式禁止走弧路径"
    ctrl.chapter_generator.generate_chapter.assert_called_once()
