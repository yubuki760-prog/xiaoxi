"""N4c：旧章节卡/摘要进入后续章 prompt 时必须保留待核标记。"""
from core.chapter_generator import ChapterGenerator


def _generator():
    generator = ChapterGenerator()
    generator._format_context_summary = ChapterGenerator._format_context_summary.__get__(generator)
    return generator


def test_stale_card_and_memory_contract_keep_warnings():
    generator = _generator()
    text = generator._format_context_summary({"card_summaries": [{
        "chapter": 1, "summary": "旧章节卡事实",
        "projection_status": "stale", "card_usable_as_current": False,
    }]}, chapter_num=2)
    assert "旧章节卡事实" in text and "不得当作最新事实" in text

    context = {"previous_summaries": [{
        "chapter": 1, "summary": "旧摘要记忆事实", "projection_status": "stale",
        "summary_usable_as_current": False,
    }]}
    memory = ChapterGenerator._collect_memory_state(generator, context, 2)
    assert any("待核线索" in fact and "旧摘要记忆事实" in fact for fact in memory["facts"])

    fresh_summary_but_stale_facts = {"previous_summaries": [{
        "chapter": 1, "summary": "新摘要", "projection_status": "current",
        "summary_usable_as_current": True,
        "facts_projection_status": "pending", "facts_usable_as_current": False,
    }]}
    memory = ChapterGenerator._collect_memory_state(generator, fresh_summary_but_stale_facts, 2)
    assert any("人物/事实投影" in fact and "新摘要" in fact for fact in memory["facts"])


def test_foreshadow_annotation_only_for_seeds_with_known_source_chapter():
    from core.projection_context_status import (
        annotate_foreshadow_seeds,
        seeds_with_projection_warnings,
    )

    class Store:
        def load(self, chapter):
            assert chapter == 1
            return type("State", (), {
                "accepted_hash": "a" * 64,
                "derived_invalidations": [{
                    "target": "foreshadow", "status": "stale",
                    "previous_source_hash": "old",
                }],
            })()

    seeds = [
        {"id": "f1", "description": "旧工牌来源", "chapter_planted": 1},
        {"id": "f2", "description": "全局规则", "chapter_planted": 0},
    ]
    annotated = annotate_foreshadow_seeds(seeds, Store())
    warned = seeds_with_projection_warnings(annotated)
    assert warned[0]["projection_status"] == "stale"
    assert "只能作为待核线索" in warned[0]["description"]
    assert "projection_status" not in warned[1]
    assert "待核线索" not in warned[1]["description"]
    assert seeds[0]["description"] == "旧工牌来源"


def test_narrative_contract_renders_stale_seed_warning():
    from core.narrative_contract import build_chapter_contract

    text = build_chapter_contract(
        arc_state={}, memory_state={}, current_chapter=2,
        seeds=[{
            "id": "f1", "description": "旧工牌来源", "status": "open",
            "chapter_planted": 1, "projection_status": "stale",
            "foreshadow_usable_as_current": False,
        }],
    )
    assert "旧工牌来源" in text and "只能作为待核线索" in text


def test_context_builder_attaches_projection_status_to_collected_seeds(tmp_path, monkeypatch):
    from core.context_builder import ContextBuilder

    builder = ContextBuilder.__new__(ContextBuilder)
    builder._cwk_world_knowledge = lambda *_args: None
    builder._cache_context = lambda *_args: None
    builder._cwk_foreshadow_manager = lambda context, *_args: False
    builder._cwk_collect_seeds = lambda *_args: [{
        "id": "f1", "description": "旧工牌来源", "chapter_planted": 1,
    }]
    monkeypatch.setattr("core.chapter_state_store.ChapterStateStore.load", lambda *_args: (_ for _ in ()).throw(
        RuntimeError("state unavailable"),
    ))
    context = {}
    result = builder._cbc_world_knowledge_and_foreshadowing(
        "task", 2, str(tmp_path), {}, {}, context,
    )
    seed = result["context"]["foreshadowing_seeds"][0]
    assert seed["projection_status"] == "state_unavailable"
    assert seed["foreshadow_usable_as_current"] is False


def test_card_projection_status_uses_real_accepted_hash(tmp_path):
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "旧稿")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="r1", fencing_token="f1", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="r1", fencing_token="f1", content="旧稿",
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="r1", fencing_token="f1",
        content_hash=candidate.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    current = ChapterGenerator._card_projection_status(store, 1)
    assert current["card_usable_as_current"] is False

    store.mark_derived_projections_current(
        1, content_hash=accepted.accepted_hash, targets=["chapter_card"],
    )
    rebuilt = ChapterGenerator._card_projection_status(store, 1)
    assert rebuilt["projection_status"] == "current" and rebuilt["card_usable_as_current"] is True
    unavailable = ChapterGenerator._card_projection_status(None, 1)
    assert unavailable["projection_status"] == "state_unavailable"
