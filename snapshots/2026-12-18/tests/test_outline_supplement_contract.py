"""传统大纲缺章补充的兼容入口与真实追加行为。"""


def test_supplement_helpers_keep_manager_compatibility_and_generator_implementation():
    from core import outline_manager as manager
    from core import outline_traditional_generator_mixin as generator

    for name in (
        "_ghsc_parse_supplement",
        "_ghsc_append_supplement",
        "_ghsc_try_supplement_once",
    ):
        assert getattr(manager, name) is getattr(generator, name)


def test_traditional_supplement_appends_structured_chapter_without_placeholder(monkeypatch):
    from core.outline_traditional_generator_mixin import OutlineTraditionalGeneratorMixin

    gen = object.__new__(OutlineTraditionalGeneratorMixin)
    gen._log = lambda *_args, **_kwargs: None
    monkeypatch.setattr(
        "core.llm_utils.llm_call",
        lambda **_kwargs: {
            "success": True,
            "content": [{"chapter_num": 2, "title": "第二章", "summary": "推进"}],
        },
    )
    chapters = [{"chapter_num": 1, "title": "第一章", "summary": "开局"}]

    gen._gho_trad_supplement_chapters(chapters, 2, "测试书", "悬疑")

    assert len(chapters) == 2
    assert chapters[1]["event_span"] == "single_scene"
    assert chapters[1]["pacing_state"] == "normal"
    assert chapters[1]["genre_tags"] == []
