# -*- coding: utf-8 -*-
"""R3 参数族真修验证：实参错位/实参个数契约（RED→GREEN）。

覆盖两簇：
1. story_aware_fallback_generator.generate_chapter_content L187-189
   select_opening_hooks/select_dialogue_patterns/select_transition_phrases
   漏传 pool 首参，StoryProfile 被塞进 hook_pool，触达即 TypeError（真 bug）。
2. outline_detail_filler.fill_outline L121-125
   异构可调用列表联合派发，step==3 路径实参个数契约（1 参）必须按 step 对齐，
   否则 TypeError 被 except 吞掉后路径静默失败。
"""
import json
import os

from core.outline_detail_filler import OutlineDetailFiller
from core.story_aware_fallback_generator import StoryAwareFallbackGenerator


def test_story_aware_generate_chapter_content_no_arg_misplacement():
    """L187-189 实参错位回归：调用三选型方法必须传 pool 首参，触达不得 TypeError。"""
    gen = StoryAwareFallbackGenerator()
    out = gen.generate_chapter_content(
        genre="悬疑解谜",
        main_character="林澈",
        synopsis="少年追查旧案",
        chapter_outline={"title": "第1章"},
        world_setting="现代都市",
    )
    assert isinstance(out, str)
    assert out.strip(), "降级生成内容不得为空"
    assert "林澈" in out, "正文应包含主角名（三段式骨架）"


def test_story_aware_select_hooks_contract():
    """选型方法契约：空池走默认、非空池返回池内元素，profile 必须是第二参。"""
    gen = StoryAwareFallbackGenerator()
    profile = gen.analyze_story_profile("悬疑解谜", "林澈", "少年追查旧案")
    assert gen.select_opening_hooks([], profile, 1) == ["故事开始了。"]
    pool = ["夜雨敲窗，旧案浮出水面。", "他推开门，尸体不见了。"]
    got = gen.select_opening_hooks(pool, profile, 1)
    assert len(got) == 1 and got[0] in pool


def test_outline_detail_filler_dispatch_arity_per_step(tmp_path):
    """fill_outline 派发契约：step1/2/4 传 (task_plan, skeleton)，step3 传 (task_plan)。

    step3 的 fake 只收 1 个参数：派发若错传 2 参，TypeError 会被 except 吞掉、
    路径 3 静默失败并落到路径 4，结果标记暴露错位。
    """
    skeleton_path = tmp_path / "skeleton.json"
    skeleton_path.write_text(
        json.dumps({"title": "T", "genre": "通用", "total_chapters": 2,
                    "words_per_chapter": 2000, "chapters": []}),
        encoding="utf-8",
    )
    filler = object.__new__(OutlineDetailFiller)
    calls = []

    def _fail(task_plan, skeleton):
        calls.append("fail2")
        raise RuntimeError("no llm")

    def _vec(task_plan):
        calls.append("vec1")
        return {"success": True, "outline": {"marker": "vec"}}

    def _fallback(task_plan, skeleton):
        calls.append("fallback2")
        return {"success": True, "outline": {"marker": "fallback"}}

    filler._try_main_llm = _fail
    filler._try_secondary_model = _fail
    filler._try_vector_retrieval = _vec
    filler._fallback_rule_based = _fallback
    filler._log = lambda msg, level="INFO": None

    result = filler.fill_outline({"genre": "通用"}, str(skeleton_path))
    assert result.get("success") is True
    assert result.get("outline", {}).get("marker") == "vec", (
        "step3 向量检索应按 1 参契约被调用并成功返回，不得因实参错位落到 fallback"
    )
    assert calls == ["fail2", "fail2", "vec1"], f"派发顺序/次数异常: {calls}"


def test_outline_detail_filler_dispatch_all_fail(tmp_path):
    """全路径失败时返回 success:False，且四个路径均按各自契约被调用一次。"""
    skeleton_path = tmp_path / "skeleton.json"
    skeleton_path.write_text(json.dumps({"chapters": []}), encoding="utf-8")
    filler = object.__new__(OutlineDetailFiller)
    calls = []

    def _fail2(task_plan, skeleton):
        calls.append("2arg")
        raise RuntimeError("x")

    def _fail1(task_plan):
        calls.append("1arg")
        raise RuntimeError("y")

    filler._try_main_llm = _fail2
    filler._try_secondary_model = _fail2
    filler._try_vector_retrieval = _fail1
    filler._fallback_rule_based = _fail2
    filler._log = lambda msg, level="INFO": None

    result = filler.fill_outline({}, str(skeleton_path))
    assert result.get("success") is False
    assert calls == ["2arg", "2arg", "1arg", "2arg"], f"派发顺序/次数异常: {calls}"
