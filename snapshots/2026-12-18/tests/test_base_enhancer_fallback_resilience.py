"""P338: base enhancer must not treat empty successful output as usable prose."""

from __future__ import annotations

from core.base_ultimate_enhancer import BaseUltimateEnhancer


class _Generator:
    def __init__(self, fallback=None):
        self.fallback = fallback or {"success": True, "content": "兜底正文" * 30}
        self.calls = 0
        self.outline_manager = None

    def generate_chapter(self, **_kwargs):
        self.calls += 1
        return self.fallback


def _enhancer(generator):
    obj = object.__new__(BaseUltimateEnhancer)
    obj.chapter_generator = generator
    obj._phase_status = {}
    obj._log = lambda *_args, **_kwargs: None
    return obj


def test_success_with_empty_content_invokes_final_fallback():
    generator = _Generator()
    enhancer = _enhancer(generator)

    result = enhancer._handle_generation_fallback(
        {"success": True, "content": "   "}, "t", 1, {}, None,
        object(), 0.0, "Phase", "phase",
    )

    assert result["content"] == "兜底正文" * 30
    assert generator.calls == 1
    assert enhancer._phase_status["phase"]["status"] == "fallback"


def test_non_mapping_result_invokes_fallback_without_crashing():
    generator = _Generator()
    enhancer = _enhancer(generator)

    result = enhancer._handle_generation_fallback(
        "bad", "t", 1, {}, None, object(), 0.0, "Phase", "phase",
    )

    assert result["success"] is True
    assert generator.calls == 1


def test_fallback_non_mapping_failure_is_normalized():
    generator = _Generator(fallback=None)
    generator.fallback = "bad"
    enhancer = _enhancer(generator)

    result = enhancer._handle_generation_fallback(
        None, "t", 1, {}, None, object(), 0.0, "Phase", "phase",
    )

    assert result["success"] is False
    assert result.get("enhancement_meta") is not None


def test_begin_pipeline_normalizes_none_task_plan():
    generator = _Generator()
    enhancer = _enhancer(generator)
    enhancer._CONTEXT_EXTRA_FIELDS = {}
    enhancer._log_pipeline_start = lambda _n: None

    start, outline, ctx = enhancer._begin_pipeline("t", 1, None, None)

    assert start > 0
    assert outline == {}
    assert ctx["task_plan"] == {}
    assert ctx["total_chapters"] == 20


def test_directives_skip_non_string_rows():
    enhancer = _enhancer(_Generator())

    result = enhancer._parse_user_directives(["不要暂停", None, 7, "加强对白"])

    assert result == {
        "use_techniques": ["加强对白"],
        "avoid_techniques": [],
    }


def test_extract_characters_accepts_only_list_rows():
    enhancer = _enhancer(_Generator())

    assert enhancer._extract_characters_from_plan(None) == []
    assert enhancer._extract_characters_from_plan({"characters": None}) == []
    assert enhancer._extract_characters_from_plan({"characters": "bad"}) == []
    assert enhancer._extract_characters_from_plan({"characters": [{"name": "沈舟"}]}) == [{"name": "沈舟"}]


def test_sanitize_result_supports_non_string_keys():
    enhancer = _enhancer(_Generator())

    clean = enhancer._sanitize_result({1: {"ok": True}, "_private": "x"})

    assert clean == {"1": {"ok": True}}


def test_generation_context_normalizes_bad_outline_and_guide():
    enhancer = _enhancer(_Generator())
    enhancer._CONTEXT_EXTRA_FIELDS = {}

    ctx = enhancer._build_generation_context(
        "t", 1, None, "bad", "bad", "玄幻", 20,
    )

    assert ctx["task_plan"] == {}
    assert ctx["chapter_outline"] == {}
    assert ctx["continuation_guide"] == {}
