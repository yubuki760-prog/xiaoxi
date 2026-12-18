"""GI-20261212-191023-2dde5d 回归：规划字段（genre/world_type/style）多源同步与冲突保留。

红线：自然写实/自然流畅等不同风格值不得静默合并；占位/中性默认可被显式值
填充但必须留痕；两个不同显式值必须保留冲突并在新写作前阻断。
"""
import pytest

from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin
from core.project_creation_service import CreationApplicationService
from core.task_planner import reconcile_setting_projection


def test_setting_placeholders_filled_from_explicit_values():
    plan = {
        "task_id": "t1",
        "genre": "玄幻",
        "world_type": "东方仙侠",
        "style": "自然写实",
        "writing_constraints": {
            "protagonist_name": "林越", "genre": "通用",
            "world_type": "默认世界", "style": "自然流畅",
        },
        "spec": {
            "main_character": "林越", "genre": "通用",
            "world_type": "默认世界", "style": "自然流畅",
            "writing_style": "自然流畅",
        },
    }
    result = reconcile_setting_projection(plan)
    assert result["status"] == "aligned"
    assert plan["spec"]["genre"] == "玄幻"
    assert plan["writing_constraints"]["world_type"] == "东方仙侠"
    assert plan["spec"]["style"] == "自然写实"
    assert plan["spec"]["writing_style"] == "自然写实"
    assert "setting_conflict" not in plan


def test_two_explicit_setting_values_conflict_preserved():
    plan = {"task_id": "t2", "genre": "玄幻", "spec": {"genre": "科幻"}}
    result = reconcile_setting_projection(plan)
    assert result["status"] == "conflict"
    assert result["field"] == "genre"
    assert plan["setting_conflict"] is True
    assert plan["genre"] == "玄幻"
    assert plan["spec"]["genre"] == "科幻"
    detail = plan.get("setting_conflict_detail") or {}
    assert detail.get("field") == "genre"
    assert detail.get("values", {}).get("task_plan") == "玄幻"
    assert detail.get("values", {}).get("spec") == "科幻"


def test_natural_style_default_replaced_with_record_not_merged():
    plan = {
        "task_id": "t3", "style": "自然写实",
        "spec": {"style": "自然流畅", "writing_style": "自然流畅"},
    }
    result = reconcile_setting_projection(plan)
    assert result["status"] == "aligned"
    assert plan["spec"]["style"] == "自然写实"
    assert plan["spec"]["writing_style"] == "自然写实"
    replaced = (plan.get("setting_alignment_replaced") or {}).get("style") or {}
    assert "自然流畅" in replaced.values()


def test_two_distinct_style_values_conflict_not_merged():
    plan = {"task_id": "t4", "style": "自然写实", "spec": {"style": "冷峻克制"}}
    result = reconcile_setting_projection(plan)
    assert result["status"] == "conflict"
    assert plan["style"] == "自然写实"
    assert plan["spec"]["style"] == "冷峻克制"


def test_conflict_marker_cleared_after_values_align():
    plan = {
        "task_id": "t5", "genre": "玄幻", "spec": {"genre": "通用"},
        "setting_conflict": True, "setting_conflict_detail": {"field": "genre"},
    }
    result = reconcile_setting_projection(plan)
    assert result["status"] == "aligned"
    assert "setting_conflict" not in plan
    assert "setting_conflict_detail" not in plan


class _StubPipeline(ChapterGenerationPipelineMixin):
    def _log(self, *args, **kwargs):
        pass


class _ReachedError(Exception):
    pass


class _StubPipelineThrough(_StubPipeline):
    def _safe_load_states(self, task_id):
        raise _ReachedError(task_id)


def test_gate_aborts_on_setting_conflict_before_writing():
    plan = {
        "setting_conflict": True,
        "setting_conflict_detail": {"field": "genre", "values": {"task_plan": "玄幻", "spec": "科幻"}},
    }
    result = _StubPipelineThrough()._ghc_load_and_gate("task_x", 1, plan, None)
    abort = result.get("abort") or {}
    assert abort.get("success") is False
    assert abort.get("error_type") == "setting_conflict"
    assert abort.get("setting_conflict") == plan["setting_conflict_detail"]


def test_gate_allows_setting_conflict_in_freeform_mode():
    plan = {"setting_conflict": True, "freeform_mode": True}
    with pytest.raises(_ReachedError):
        _StubPipelineThrough()._ghc_load_and_gate("task_x", 1, plan, None)


class _StubCreationOwner:
    def _log(self, message, level="INFO"):
        pass


def test_creation_expansion_fills_style_placeholders():
    service = CreationApplicationService(_StubCreationOwner())
    spec = {
        "title": "未命名项目", "genre": "通用", "world_type": "默认世界",
        "main_character": "主角", "total_word_count": 50000,
        "words_per_chapter": 2500, "style": "自然流畅", "writing_style": "自然流畅",
    }
    expanded = {
        "title": "林越纪", "genre": "玄幻", "world_type": "东方仙侠",
        "main_character": "林越", "total_word_count": 200000,
        "words_per_chapter": 2500, "style": "自然写实", "writing_style": "自然写实",
    }
    filled = []
    out = service._apply_expanded_fields(spec, expanded, "写个玄幻", "写个玄幻", filled)
    assert out["style"] == "自然写实"
    assert out["writing_style"] == "自然写实"
    assert "style" in filled
    assert "writing_style" in filled
