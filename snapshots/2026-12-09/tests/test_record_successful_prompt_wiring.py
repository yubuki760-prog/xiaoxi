# -*- coding: utf-8 -*-
"""大纲学习回路 record_successful_prompt 接线护栏（红相先行，2026-10-07）。

断点背景：enhanced_outline_generator._learning_cycle 改写出验证通过的大纲后，
以 `hasattr(learning_engine, 'record_successful_prompt')` 守卫调用一个不存在的方法，
守卫恒 False 静默跳过——SelfLearningEngine 有失败学习（record_failure）
却无成功 Prompt 入口，大纲学习回路零入账（WQT 同款死守卫断链）。

打地鼠标注：
  - 在调用侧另起旁路直写 experience_index.json = 红（必须走 record_successful_prompt）；
  - 保留 hasattr 静默守卫吞掉断链 = 红（方法必须真实存在并被直接调用）；
  - record_successful_prompt 绕过 save_cross_project_experience 另写存储 = 红
    （save_cross_project_experience 必须是经验库唯一写入口）；
  - 入账失败抛异常毁掉已验证的大纲 = 红（学习失败不得影响小说生成）。
"""
import inspect
import json

import core.enhanced_outline_generator as eog_mod
from core.self_learning_engine import SelfLearningEngine


def _make_engine(tmp_path):
    """最小构造：绕过 __init__ 的建目录/联网副作用，只给 _log/经验库必要属性。"""
    eng = SelfLearningEngine.__new__(SelfLearningEngine)
    eng.log_callback = lambda msg: None
    eng.experience_db_dir = str(tmp_path)
    return eng


# ---------------------------------------------------------------------------
# 1. 结构化入口：改写成功的大纲 → 跨工程经验库
# ---------------------------------------------------------------------------
def test_record_successful_prompt_persists_experience(tmp_path):
    eng = _make_engine(tmp_path)
    outline = {"title": "雾都迷案", "chapters": [{"chapter": 1, "summary": "开篇引入"}]}

    exp_id = eng.record_successful_prompt(
        original_prompt="写一部民国推理小说",
        improved_prompt="写一部民国推理小说，以雾都连环案为主线，只返回合法 JSON",
        result_outline=outline,
    )

    assert exp_id, "入账必须返回经验 ID（空串=写入失败）"

    data = json.loads((tmp_path / "experience_index.json").read_text(encoding="utf-8"))
    assert len(data["experiences"]) == 1
    exp = data["experiences"][0]
    assert exp["id"] == exp_id
    assert "写一部民国推理小说" in exp["topic"]
    assert "只返回合法 JSON" in exp["solution"]          # 改写后 Prompt 沉淀
    assert "雾都迷案" in exp["solution"]                 # 验证通过的大纲沉淀
    assert "success" in exp["tags"]


# ---------------------------------------------------------------------------
# 2. 唯一写入口：必须委托 save_cross_project_experience
# ---------------------------------------------------------------------------
def test_record_successful_prompt_delegates_to_experience_sink(tmp_path):
    eng = _make_engine(tmp_path)
    calls = []

    def spy(project_id, topic, solution, chapter_range="", confidence=0.7, tags=None):
        calls.append((project_id, topic, solution, confidence, tuple(tags or [])))
        return "spy-id"

    eng.save_cross_project_experience = spy

    ret = eng.record_successful_prompt(
        original_prompt="原始需求",
        improved_prompt="改写后的需求 Prompt",
        result_outline={"title": "t"},
    )

    assert ret == "spy-id", "必须透传经验库写入口的返回值"
    assert len(calls) == 1, "必须且只能经 save_cross_project_experience 落库（禁旁路直写）"
    assert calls[0][0] == "enhanced_outline_generator"
    assert "success" in calls[0][4]


# ---------------------------------------------------------------------------
# 3. 接线点：直接调用，禁 hasattr 静默守卫
# ---------------------------------------------------------------------------
def test_outline_generator_wired_without_silent_guard():
    src = inspect.getsource(eog_mod.EnhancedOutlineGenerator._learning_cycle)
    assert ".record_successful_prompt(" in src, "学习回路必须真实调用入账入口"
    assert "hasattr(self.controller.learning_engine, \"record_successful_prompt\")" not in src, \
        "禁止 hasattr 静默守卫吞掉断链（打地鼠标注）"
    assert "hasattr(self.controller.learning_engine, 'record_successful_prompt')" not in src, \
        "禁止 hasattr 静默守卫吞掉断链（打地鼠标注）"


# ---------------------------------------------------------------------------
# 4. 稳健性：入账失败不得毁掉已验证通过的大纲
# ---------------------------------------------------------------------------
def test_record_successful_prompt_never_breaks_generation_on_sink_failure(tmp_path):
    eng = _make_engine(tmp_path)

    def boom(**kwargs):
        raise RuntimeError("experience db down")

    eng.save_cross_project_experience = boom

    ret = eng.record_successful_prompt(
        original_prompt="原始需求",
        improved_prompt="改写后的需求 Prompt",
        result_outline={"title": "t"},
    )

    assert ret == "", "写库失败返回空 ID，但绝不允许向上抛异常"
