# -*- coding: utf-8 -*-
"""
开篇成绩并入报告输出测试（暂缓项落地 2026-10-07）
=================================================
打地鼠标注：本文件锁定「开篇专项成绩 → 章节评估报告输出」链路，禁止移除任何用例。
接入设计：_handle_chapter_evaluation 消费 quality_inspector 返回的 special_* 六键，
在评估反馈中输出开篇专项成绩/评级/红旗；无 special_* 时输出零变化。
"""
import inspect

import pytest

from core.ai_controller import AIController


def _make_controller(tmp_path, eval_res):
    """轻量构造：绕过重量级 __init__，只挂评估链路所需依赖"""
    ctl = AIController.__new__(AIController)
    ctl.current_task_id = "t1"
    ctl._get_current_task_id = lambda: "t1"

    class _Planner:
        def get_plan(self, task_id):
            return {"project_dir": str(tmp_path)}

    class _Inspector:
        def inspect_chapter(self, content, chapter_num, quality_rules, task_plan):
            return dict(eval_res)

    ctl.task_planner = _Planner()
    ctl.quality_inspector = _Inspector()
    return ctl


def _write_chapter(tmp_path, chap_num=1):
    chap_dir = tmp_path / "02_章节" / f"第{chap_num:03d}章"
    chap_dir.mkdir(parents=True, exist_ok=True)
    (chap_dir / f"第{chap_num:03d}章.txt").write_text("这是开篇正文内容。", encoding="utf-8")


class TestOpeningScoreInReport:
    def test_special_score_merged_into_feedback(self, tmp_path):
        # 🌟 打地鼠防线：开篇专项成绩必须并入评估报告输出
        _write_chapter(tmp_path)
        ctl = _make_controller(tmp_path, {
            "score": 72, "issues": ["问题A"],
            "special_score": 65, "special_grade": "D",
            "special_red_flags": ["开篇即说明书式世界观介绍"],
        })
        res = ctl._handle_chapter_evaluation("", {"target_chapters": [1]})
        assert res["action"] == "chapter_evaluated"
        exp = res["explanation"]
        assert "开篇专项" in exp, "开篇成绩未并入报告输出"
        assert "65" in exp and "D" in exp, "开篇专项分数/评级未输出"
        assert "开篇即说明书式世界观介绍" in exp, "开篇红旗未输出"

    def test_no_special_keys_output_unchanged(self, tmp_path):
        # 🌟 兼容性红线：普通章节(无 special_*)报告输出零变化
        _write_chapter(tmp_path)
        ctl = _make_controller(tmp_path, {"score": 88, "issues": []})
        res = ctl._handle_chapter_evaluation("", {"target_chapters": [1]})
        exp = res["explanation"]
        assert "开篇专项" not in exp
        assert "得分 88/100" in exp, "原评估反馈格式被破坏"

    def test_special_score_none_not_merged(self, tmp_path):
        # 🌟 special_score 为 None(评分异常)时不输出空成绩行
        _write_chapter(tmp_path)
        ctl = _make_controller(tmp_path, {"score": 70, "issues": [], "special_score": None})
        res = ctl._handle_chapter_evaluation("", {"target_chapters": [1]})
        assert "开篇专项" not in res["explanation"]

    def test_feedback_consumes_special_keys_locked(self):
        # 🌟 打地鼠防线：报告输出必须消费 special_score(源码锁定)
        src = inspect.getsource(AIController._handle_chapter_evaluation)
        assert "special_score" in src, "开篇成绩并入报告输出的消费点被移除"
        assert "special_red_flags" in src, "开篇红旗输出点被移除"
