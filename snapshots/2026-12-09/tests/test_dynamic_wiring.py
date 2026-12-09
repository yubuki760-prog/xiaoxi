# tests/test_dynamic_wiring.py
"""P5-4 接线契约测试：动态 Prompt 注入 + 动态分类登记 + 规划缓存。"""
import json

import core.chapter_generator as cg_module
import core.prompt_planner as planner
from core import dynamic_kind_registry as kind_registry
from core.chapter_generator import ChapterGenerator


def _cg():
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


def _fake_plan(modules=None):
    return {
        "modules": modules or [],
        "new_module": None,
        "reason": "test",
        "mode": "llm",
        "cached": False,
    }


class TestDynamicPromptBlock:
    def test_renders_selected_module(self, monkeypatch, tmp_path):
        module = {"module_id": "recall", "name": "回忆过渡", "draft": "用一两句交代回忆与当下的落差",
                  "variables": [], "status": "active"}
        monkeypatch.setattr(planner, "plan_chapter", lambda *a, **k: _fake_plan([module]))
        block = _cg()._ghc_build_dynamic_prompt_block(
            {"characters": ["李默"], "project_dir": str(tmp_path)}, 12
        )
        assert "本章补充提醒·回忆过渡" in block
        assert "用一两句交代回忆" in block

    def test_no_project_dir_skips(self, monkeypatch):
        called = []
        monkeypatch.setattr(planner, "plan_chapter", lambda *a, **k: called.append(1) or _fake_plan([]))
        assert _cg()._ghc_build_dynamic_prompt_block({"characters": ["李默"]}, 12) == ""
        assert called == []

    def test_switch_off_returns_empty(self, monkeypatch, tmp_path):
        monkeypatch.setattr(cg_module, "DYNAMIC_PROMPTS_ENABLED", False)
        assert _cg()._ghc_build_dynamic_prompt_block({"project_dir": str(tmp_path)}, 12) == ""

    def test_variable_missing_skips_module(self, monkeypatch, tmp_path):
        module = {"module_id": "recall", "name": "回忆过渡", "draft": "交代{emotion}",
                  "variables": ["emotion"], "status": "active"}
        monkeypatch.setattr(planner, "plan_chapter", lambda *a, **k: _fake_plan([module]))
        assert _cg()._ghc_build_dynamic_prompt_block({"project_dir": str(tmp_path)}, 12) == ""

    def test_injected_into_core_constraints(self, monkeypatch, tmp_path):
        module = {"module_id": "recall", "name": "回忆过渡", "draft": "交代回忆", "variables": [], "status": "active"}
        monkeypatch.setattr(planner, "plan_chapter", lambda *a, **k: _fake_plan([module]))
        blocks = []
        _cg()._ghc_append_core_constraints(
            blocks, {"characters": ["李默"], "project_dir": str(tmp_path)}, chapter_num=12
        )
        assert blocks and "回忆过渡" in blocks[0]


class TestPlanCache:
    def test_cache_roundtrip(self, tmp_path):
        cg = _cg()
        cache = {"sig": {"modules": [], "mode": "llm"}}
        cg._ghc_save_plan_cache(str(tmp_path), cache)
        assert cg._ghc_load_plan_cache(str(tmp_path)) == cache

    def test_cache_no_project(self):
        cg = _cg()
        assert cg._ghc_load_plan_cache("") == {}
        assert cg._ghc_save_plan_cache("", {}) is None


class TestDynamicKinds:
    def test_records_non_stable_type(self, tmp_path):
        claims = [{"kind": "character_entry", "type": "仪式跃迁", "content": "献祭获得力量", "_hash": "h1"}]
        cg = _cg()
        cg._ghc_record_dynamic_kinds(claims, 5, str(tmp_path))
        registry = kind_registry.load_registry(str(tmp_path))
        kind = kind_registry.find_kind(registry, "仪式跃迁")
        assert kind is not None and kind["hit_count"] == 1
        # 第二章再命中 → trial
        cg._ghc_record_dynamic_kinds(claims, 6, str(tmp_path))
        registry = kind_registry.load_registry(str(tmp_path))
        assert kind_registry.find_kind(registry, "仪式跃迁")["status"] == "trial"

    def test_stable_type_ignored(self, tmp_path):
        claims = [{"kind": "character_entry", "type": "成长", "content": "筑基", "_hash": "h2"}]
        _cg()._ghc_record_dynamic_kinds(claims, 5, str(tmp_path))
        assert kind_registry.load_registry(str(tmp_path))["kinds"] == []

    def test_switch_off(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cg_module, "DYNAMIC_KINDS_ENABLED", False)
        claims = [{"kind": "character_entry", "type": "仪式跃迁", "content": "x", "_hash": "h3"}]
        _cg()._ghc_record_dynamic_kinds(claims, 5, str(tmp_path))
        assert kind_registry.load_registry(str(tmp_path))["kinds"] == []

    def test_new_module_persisted(self, tmp_path, monkeypatch):
        plan = {**_fake_plan([]), "new_module": {
            "name": "回忆过渡", "purpose": "过渡", "draft": "交代回忆", "variables": [],
            "mutex_group": "", "conflict_tags": [],
        }}
        monkeypatch.setattr(planner, "plan_chapter", lambda *a, **k: plan)
        _cg()._ghc_build_dynamic_prompt_block({"project_dir": str(tmp_path)}, 12)
        from core import dynamic_prompt_library as prompt_lib
        library = prompt_lib.load_library(str(tmp_path))
        assert prompt_lib.find_module(library, "回忆过渡") is not None
