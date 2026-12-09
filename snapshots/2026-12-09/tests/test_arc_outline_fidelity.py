"""弧生成必须保留全局章号、本区间章纲和身份事实，不得只拿粗略弧摘要。"""
from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin
from core.plot_arc_generator import PlotArcGenerator, _fom_renumber_chapters


def test_volume_two_global_chapter_numbers_survive_adapter():
    chapters = [
        {"chapter_num": 5, "title": "第五章", "summary": "旧案新证据", "key_scenes": ["找到录音"]},
        {"chapter_num": 6, "title": "第六章", "summary": "追踪信号源", "key_scenes": ["进入机房"]},
    ]
    normalized = _fom_renumber_chapters([dict(ch) for ch in chapters])
    assert [ch["chapter_num"] for ch in normalized] == [5, 6]

    arcs = PlotArcGenerator.from_outline_manager({"chapters": chapters, "volumes": []})
    covered = [number for arc in arcs for number in arc["chapter_span"]]
    assert covered == [5, 6]


def test_duplicate_and_missing_chapter_numbers_are_repaired_without_flattening_valid_ones():
    chapters = [
        {"chapter_num": 5, "summary": "甲"},
        {"chapter_num": 5, "summary": "乙"},
        {"chapter_num": 8, "summary": "丙"},
    ]
    normalized = _fom_renumber_chapters([dict(ch) for ch in chapters])
    assert [ch["chapter_num"] for ch in normalized] == [5, 6, 8]


def test_cross_boundary_arc_is_clipped_and_only_requested_chapter_outline_is_rendered():
    arc = {
        "summary": "跨边界弧",
        "chapter_span": [1, 5],
        "chapters": [
            {"chapter_num": n, "summary": f"第{n}章摘要", "key_scenes": [f"场景{n}"]}
            for n in range(1, 6)
        ],
    }
    captured = {}

    class Generator:
        def generate_plot_arc(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(success=False, chapters=[], chapter_splits=[], quality_score=None)

    class Host(AIControllerHelperMixin):
        plot_arc_generator = Generator()

        def _log(self, *_args, **_kwargs):
            return None

    host = Host()
    plan = {
        "task_id": "t1", "words_per_chapter": 2500,
        "main_character": "沈砚秋", "main_character_pronoun": "她",
    }
    host._gcba_per_arc_generate(plan, [arc], 2, 3, lambda *args: None)
    clipped = captured["arc_outline"]
    assert clipped["chapter_span"] == [2, 3]
    assert [ch["chapter_num"] for ch in clipped["chapters"]] == [2, 3]
    assert clipped["chapters"][0]["summary"] == "第2章摘要"
    assert captured["target_total_words"] == 5000


def test_arc_prompt_contains_selected_chapter_beats_and_authoritative_identity():
    generator = object.__new__(PlotArcGenerator)
    task_plan = {
        "title": "测试书", "genre": "悬疑", "main_character": "沈砚秋",
        "main_character_pronoun": "她", "narrative_pov": "第三人称限知",
        "world_type": "近未来都市", "start_chapter": 5,
        "words_per_chapter": 2500, "forbidden_settings": [],
    }
    arc = {
        "summary": "追踪旧案信号",
        "chapter_span": [5, 5],
        "chapters": [{
            "chapter_num": 5,
            "title": "机房回声",
            "summary": "沈砚秋定位地下机房",
            "scene_purpose": "让她获得第一份直接证据",
            "key_scenes": ["修复录音机", "发现被删除的频段"],
        }],
    }
    prompt = generator._build_continuation_prompt(
        task_plan=task_plan, arc_outline=arc, existing_content="",
        remaining_events=["发现被删除的频段"], target_words=2500,
        previous_context="", iteration=1, force_opening=False,
    )
    assert "机房回声" in prompt
    assert "让她获得第一份直接证据" in prompt
    assert "修复录音机" in prompt and "发现被删除的频段" in prompt
    assert "沈砚秋" in prompt and "代词" in prompt and "她" in prompt
    assert "第 5 章" in prompt or "第5章" in prompt
