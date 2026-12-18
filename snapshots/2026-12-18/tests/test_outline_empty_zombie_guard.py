# -*- coding: utf-8 -*-
"""50w OUT-05 修复③b —— 空大纲僵尸态缺口回归（RED 先行）

缺陷（probe_out_50w.py OUT-05 取证 + 代码定位）：
  「从零生成」识别仅认 outline 为 None/空 dict（ai_controller._outline_confirm_load_outline
  `if not outline_data`），文件存在但 0 章的僵尸大纲（{"chapters": [], ...}）直接放行：
  confirm_outline 静默成功 → dispatch 批量 → 门禁按契约拒绝（成功0/失败1），
  无任何"大纲为空"提示（产品僵尸态缺口）。

契约：
  1. OutlineManager.is_empty_outline = 僵尸判定单源（chapters 空且 volumes 空 = 僵尸；
     volumes 非空 / volume_only 卷纲 = 有效，不误伤 volume_only 模式）。
  2. confirm_outline 遇僵尸大纲 → 显式失败（error 含"大纲为空"），不再静默成功、
     不写对账账本。
  3. _outline_confirm_load_outline 遇僵尸大纲 → 视同不存在，走从零生成（generate_outline）。
红线（tests/conftest.py）：禁 skip/xfail、禁外网、落盘走 tmp_path、禁 note_quiet_fallback。
"""
from types import SimpleNamespace

import core.ai_controller as aic
from core.outline_manager import OutlineManager


ZOMBIE = {"title": "空壳", "chapters": [], "volumes": []}
VOLUME_ONLY_OK = {"volume_only": True, "chapters": [], "volumes": [{"volume_num": 1}]}
CHAPTERS_OK = {"chapters": [{"chapter_num": 1, "title": "第 1 章"}]}


def test_is_empty_outline_judgment_single_source():
    """僵尸判定单源：0 章且无卷 = 僵尸；有章或有卷 = 有效。"""
    assert OutlineManager.is_empty_outline(ZOMBIE) is True
    assert OutlineManager.is_empty_outline({"title": "只有标题"}) is True
    assert OutlineManager.is_empty_outline(None) is True
    assert OutlineManager.is_empty_outline([]) is True
    assert OutlineManager.is_empty_outline(CHAPTERS_OK) is False
    assert OutlineManager.is_empty_outline(VOLUME_ONLY_OK) is False


def test_confirm_outline_rejects_empty_zombie(monkeypatch):
    """僵尸大纲确认必须显式失败（error 含"大纲为空"），禁止静默成功。"""
    eng = OutlineManager()
    monkeypatch.setattr(OutlineManager, "get_outline", lambda self, tid, **k: dict(ZOMBIE))
    res = eng.confirm_outline("task_zombie_001")
    assert res.get("success") is False, f"僵尸大纲不得确认成功，实得 {res}"
    assert "大纲为空" in str(res.get("error", "")), f"错误须点明大纲为空，实得 {res}"


def test_confirm_outline_allows_volume_only_outline(monkeypatch):
    """护栏：volume_only 卷纲（chapters 空但 volumes 非空）不是僵尸，确认照常成功。"""
    eng = OutlineManager()
    monkeypatch.setattr(OutlineManager, "get_outline", lambda self, tid, **k: dict(VOLUME_ONLY_OK))
    res = eng.confirm_outline("task_vo_001")
    assert res.get("success") is True, f"volume_only 卷纲确认不应被僵尸守卫误伤，实得 {res}"


def test_outline_confirm_load_triggers_from_zero_generation(monkeypatch):
    """僵尸大纲在确认链加载段视同不存在 → 触发从零生成（generate_outline）。"""
    calls = {"gen": 0, "world": 0}

    class _Mgr:
        def get_outline(self, tid, **k):
            return dict(ZOMBIE)

        def generate_outline(self, task_plan):
            calls["gen"] += 1
            return {"success": True, "chapters": [{"chapter_num": 1}]}

        @staticmethod
        def is_empty_outline(outline):
            return OutlineManager.is_empty_outline(outline)

    fake_self = SimpleNamespace(
        outline_manager=_Mgr(),
        state_manager=None,
        _log=lambda *a, **k: None,
        _auto_generate_world_models=lambda *a, **k: calls.__setitem__("world", calls["world"] + 1),
    )
    outline_data, early = aic._outline_confirm_load_outline(
        fake_self, {"task_id": "task_zombie_002"}, "测试"
    )
    assert early is None, f"僵尸大纲应走从零生成而非提前返回错误，实得 {early}"
    assert calls["gen"] == 1, "僵尸大纲必须触发一次从零生成（generate_outline）"
    assert outline_data and outline_data.get("success") is True
