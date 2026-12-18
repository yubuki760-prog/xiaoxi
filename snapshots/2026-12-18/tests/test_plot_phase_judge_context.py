"""阶段判断必须随真实冲突/情绪上下文变化，空题材不得误命中玄幻。"""
from core.plot_phase_judge_engine import PhaseJudgeOrchestrator


def test_conflict_changes_result_for_same_chapter_cache_key():
    orchestrator = PhaseJudgeOrchestrator()
    base = {"total_chapters": 100, "genre": "悬疑", "user_pacing": "normal"}
    quiet = orchestrator.judge_chapter_phase(
        20, {**base, "suspense_threads": [], "active_conflicts": []},
    )
    tense = orchestrator.judge_chapter_phase(
        20, {**base, "suspense_threads": ["线索"], "active_conflicts": ["冲突"] * 4},
    )
    assert quiet.key_factors[2].startswith("冲突密度=无")
    assert tense.key_factors[2].startswith("冲突密度=高")
    assert tense.tension_target > quiet.tension_target


def test_emotional_tone_participates_in_cache_and_directive():
    orchestrator = PhaseJudgeOrchestrator()
    base = {"total_chapters": 100, "genre": "都市"}
    calm = orchestrator.judge_chapter_phase(
        85, {**base, "user_emotional_tone": "治愈温馨"},
    )
    intense = orchestrator.judge_chapter_phase(
        85, {**base, "user_emotional_tone": "紧张激烈"},
    )
    assert calm.key_factors[4].startswith("情绪基调=低能")
    assert intense.key_factors[4].startswith("情绪基调=高能")
    assert intense.tension_target > calm.tension_target
    calm_directive = orchestrator.generate_phase_directive(calm)
    intense_directive = orchestrator.generate_phase_directive(intense)
    assert "节奏起伏" in calm_directive
    assert "剧情推进" in intense_directive


def test_empty_genre_uses_unknown_profile_not_first_substring_match():
    orchestrator = PhaseJudgeOrchestrator()
    for genre in ("", "   "):
        judgment = orchestrator.judge_chapter_phase(
            10, {"total_chapters": 100, "genre": genre},
        )
        assert "题材=未识别" in judgment.key_factors[1]
