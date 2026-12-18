"""project_dir 在章节生成与上下文桥接中的注入和路径回退。"""
from __future__ import annotations


def test_project_dir_is_injected_before_context_builder_runs(tmp_path):
    from core.chapter_generator import ChapterGenerator
    from core.context_builder import ContextBuilder

    generator = object.__new__(ChapterGenerator)
    project_dir = str(tmp_path)
    generator.task_plan = {"project_dir": project_dir, "main_character": "沈薇"}
    generator.context_builder = object.__new__(ContextBuilder)
    generator.context_builder.task_plan = {}
    generator.context_builder.project_dir = ""
    generator.context_builder._log = lambda *args, **kwargs: None
    generator._log = lambda *args, **kwargs: None
    observed = []

    def build_context(_task_id, _chapter, _seed):
        observed.append((
            generator.context_builder.task_plan.get("project_dir"),
            generator.context_builder.project_dir,
            generator.context_builder._cbc_locate_project_dir(_task_id),
        ))
        return {"world_setting": "已有世界设定"}

    generator._build_context_with_cards = build_context
    generator._safe_build_context("task-1", 1, {}, {}, {})

    assert observed == [(project_dir, project_dir, project_dir)]


def test_project_dir_injection_without_task_plan_is_non_fatal():
    from types import SimpleNamespace

    from core.chapter_generator import ChapterGenerator

    generator = object.__new__(ChapterGenerator)
    generator.context_builder = SimpleNamespace(task_plan={"project_dir": "stale"})

    generator._sbc_inject_project_dir()

    assert generator.context_builder.task_plan == {}
