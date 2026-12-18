"""P326: malformed plan metadata must not abort outline preparation."""

from __future__ import annotations

from core.outline_generation_orchestration_mixin import OutlineGenerationOrchestrationMixin
from core.safe_utils import safe_int


class _Outline(OutlineGenerationOrchestrationMixin):
    def _safe_int(self, value, default=0):
        return safe_int(value, default)

    def _log(self, *_args, **_kwargs):
        pass

    def _build_outline_constraint_packet(self, _plan, _project_dir):
        return {"_hash": "h"}

    def _render_outline_constraints(self, _packet):
        return "constraints"

    def _has_explicit_value(self, value):
        return value not in (None, "")


def test_target_total_words_string_is_safely_divided():
    outline = _Outline()

    _, _chapters, wpc = outline._gho_enrich_from_root(
        {"target_total_words": "60000"}, "主角", 30, 0, True, False,
    )

    assert wpc == 2000


def test_ledger_bad_surface_rows_are_skipped():
    outline = _Outline()

    name = outline._gho_enrich_main_char_from_ledger(
        {"surface_settings": [None, "bad", 7, {"category": "主角设定", "name": "林夏"}]},
        "主角",
    )

    assert name == "林夏"


def test_non_mapping_task_plan_returns_structured_error():
    outline = _Outline()

    result = outline._gho_prepare_context(None)

    assert result["ok"] is False
    assert "task_plan" in result["error"]


def test_bad_nested_metadata_does_not_abort_prepare(tmp_path):
    outline = _Outline()
    plan = {
        "task_id": "task-1",
        "project_dir": str(tmp_path),
        "title": None,
        "genre": 7,
        "main_character": None,
        "writing_constraints": "bad",
        "setting_ledger": ["bad", None],
        "fallback_meta": "bad",
        "long_form_policy": 7,
        "total_chapters": "30",
        "words_per_chapter": "2500",
    }

    result = outline._gho_prepare_context(plan)

    assert result["ok"] is True
    assert result["total_chapters"] == 30
    assert result["words_per_chapter"] == 2500
    assert isinstance(result["title"], str)
    assert isinstance(result["genre"], str)
    assert isinstance(result["main_char"], str)
