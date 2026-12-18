"""P330: malformed LLM responses and volume rows must preserve previous outline data."""

from __future__ import annotations

from core.outline_traditional_generator_mixin import (
    OutlineTraditionalGeneratorMixin,
    _ghsc_parse_supplement,
)


class _Outline(OutlineTraditionalGeneratorMixin):
    def _gho_is_valid_volume_outline(self, _data, _expected):
        return False

    def _log(self, *_args, **_kwargs):
        pass

    def _gho_safe_call_llm_json(self, *_args, **_kwargs):
        return None

    def _gho_normalize_volume_outline_payload(self, _payload):
        return None

    def _safe_int(self, value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default


def test_supplement_parser_accepts_non_mapping_response():
    class _Owner:
        pass

    assert _ghsc_parse_supplement(_Owner(), None) is None
    assert _ghsc_parse_supplement(_Owner(), "bad") is None


def test_compact_regen_none_response_keeps_existing_volume():
    outline = _Outline()
    existing = [{"chapter_num": 1}]

    result = outline._ghot_compact_regen(
        existing, 1, 1, "书名", "主角", "约束", "题材", "system", 100,
    )

    assert result is existing


def test_final_regen_non_mapping_response_keeps_existing_volume():
    outline = _Outline()
    outline._gho_safe_call_llm_json = lambda *_args, **_kwargs: "bad"
    existing = [{"chapter_num": 1}]

    result = outline._ghot_final_regen(
        existing, 1, 1, 1, "书名", "约束", "system", 100,
    )

    assert result is existing


def test_three_round_bad_volume_metadata_does_not_crash_before_llm(monkeypatch):
    outline = _Outline()

    class _Progress:
        def next_stage(self, *_args):
            pass

        def update(self, *_args, **_kwargs):
            pass

    monkeypatch.setattr(
        "core.outline_traditional_generator_mixin.json.dumps",
        lambda *_args, **_kwargs: "{}",
    )

    # 让首轮之后的调用立即返回，仅验证提示词构造与响应边界不炸。
    outline._gho_safe_call_llm_json = lambda *_args, **_kwargs: None
    try:
        outline._ghot_llm_three_rounds(
            1, 1, 1, 1, "书名", "题材", "主角", "约束",
            None, {"core_conflict": "", "volume_breakdown": []},
            [None, "bad", {"chapter_num": 1, "title": "章", "summary": "概要"}],
            _Progress(),
        )
    except Exception as exc:  # pragma: no cover - 仅用于定位剩余主链异常
        raise AssertionError(type(exc).__name__ + ": " + str(exc)) from exc


def test_build_all_chapters_accepts_non_mapping_volume_row(tmp_path):
    outline = _Outline()
    outline._gho_trad_try_reuse_volume = lambda *_args: ([{"chapter_num": 1}], True)
    chapters = []

    error = outline._gho_trad_build_all_chapters(
        [None], chapters, 1, 1, str(tmp_path), "hash", "书名", "题材",
        "主角", "约束", {}, {}, {}, str(tmp_path), None,
    )

    assert error is None
    assert chapters == [{"chapter_num": 1}]
