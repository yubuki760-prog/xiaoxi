# tests/test_unified_fact_pipeline.py
"""P4-3/4 全类事实统一管道接线契约测试。

覆盖：提取结果 → Claim（八类）、按管道保留结果回填 facts、统一管道一次校验、
preverified 条目直接落盘（不再二次校验）、旧路径兼容。
"""
import core.chapter_generator as cg_module
import core.fact_pipeline as fp
from core.chapter_generator import ChapterGenerator

CONTENT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断，他只握着半截断剑。"

FACTS = {
    "entities": [{"name": "青锋剑", "description": "李默佩剑", "evidence": "青锋剑应声崩断"}],
    "character_entries": [{"character": "李默", "type": "成长", "content": "剑断", "evidence": "青锋剑应声崩断"}],
    "hooks": [{"name": "断剑之谜", "description": "断剑暗藏秘密", "evidence": "青锋剑应声崩断"}],
    "timeline_events": [{"event": "剑断", "time_anchor": "第10天", "evidence": "青锋剑应声崩断"}],
    "causality_links": [{"cause": "剑断", "effect": "李默受伤", "evidence": "青锋剑应声崩断"}],
    "scene_updates": [{"scene_name": "战场", "state_change": "化为废墟", "evidence": "青锋剑应声崩断"}],
    "world_rules": "剑修可御剑",
    "world_rules_evidence": "李默握紧青锋剑",
    "location": "青云山",
    "location_evidence": "李默握紧青锋剑",
}


class FakeRepo:
    def __init__(self):
        self.cards = [{"name": "李默", "card_id": "card_limo", "character_assets": {"stages": []}}]
        self.updated = {}

    def list_cards(self):
        return self.cards

    def update_assets(self, card_id, assets):
        self.updated[card_id] = assets
        return True

    def add_card(self, card):
        self.cards.append({"name": card.get("name", ""), "card_id": card.get("name", ""), "character_assets": {}})


def _cg(repo=None):
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    if repo is not None:
        generator._ghc_resolve_setting_repo = lambda: repo
    return generator


class TestClaimsFromSources:
    def test_collects_all_kinds(self):
        claims, refs = fp.claims_from_sources(FACTS, 5)
        kinds = {claim["kind"] for claim in claims}
        assert kinds == {
            "setting_entity", "character_entry", "hook", "timeline_event",
            "causality_link", "scene_update", "world_rule", "location",
        }
        assert refs["entity"] and refs["entry"] and refs["fact"] and refs["scalar"]

    def test_empty_facts(self):
        claims, refs = fp.claims_from_sources(None, 5)
        assert claims == [] and refs["entity"] == {}


class TestUnifiedResult:
    def test_filters_by_kept_hashes(self):
        claims, refs = fp.claims_from_sources(FACTS, 5)
        hook_claim = next(c for c in claims if c["kind"] == "hook")
        digest = fp.claim_hash(hook_claim)
        result = ChapterGenerator._ghc_build_unified_result(FACTS, refs, {"hook": {digest}}, {"kept": [], "rejected": [], "mode": "llm"})
        assert len(result["facts"]["hooks"]) == 1
        assert result["facts"]["entities"] == []
        assert result["facts"]["timeline_events"] == []
        assert result["facts"]["world_rules"] is None
        assert result["entries"] == []

    def test_keeps_entries_and_scalars(self):
        claims, refs = fp.claims_from_sources(FACTS, 5)
        kept = {}
        for claim in claims:
            kept.setdefault(claim["kind"], set()).add(fp.claim_hash(claim))
        result = ChapterGenerator._ghc_build_unified_result(FACTS, refs, kept, {"kept": [], "rejected": [], "mode": "llm"})
        assert result["facts"]["world_rules"] == "剑修可御剑"
        assert result["facts"]["location"] == "青云山"
        assert len(result["entries"]) == 1
        assert len(result["facts"]["causality_links"]) == 1


class TestUnifiedRun:
    def test_runs_one_plan_call(self, monkeypatch):
        calls = []

        def fake_plan(claims, text, forbidden=(), llm_call=None, window=200):
            calls.append(claims)
            kept = [dict(claim, _hash=fp.claim_hash(claim)) for claim in claims]
            return {"kept": kept, "rejected": [], "mode": "llm"}

        monkeypatch.setattr(fp, "plan_pipeline", fake_plan)
        result = _cg()._ghc_run_unified_pipeline(FACTS, CONTENT, 5, ())
        assert len(calls) == 1
        assert result is not None and len(result["entries"]) == 1

    def test_no_claims_returns_none(self):
        assert _cg()._ghc_run_unified_pipeline({"entities": []}, CONTENT, 5, ()) is None


class TestPreverifiedApply:
    def test_preverified_skips_secondary_verify(self, monkeypatch):
        repo = FakeRepo()
        cg = _cg(repo)

        def boom(*args, **kwargs):
            raise AssertionError("preverified 不应再触发二次校验")

        monkeypatch.setattr(cg, "_ghc_verify_entities", boom)
        monkeypatch.setattr(cg, "_ghc_filter_entity_evidence", boom)
        entry = {"type": "成长", "content": "剑断", "character": "李默", "chapter_start": 5, "evidence": "青锋剑应声崩断"}
        stats = cg._ghc_feedback_character_entries(
            [], CONTENT, 5, repo, preverified=[(entry, [])]
        )
        assert len(stats["added"]) == 1
        assert repo.updated["card_limo"]["entries"][0]["content"] == "剑断"

    def test_old_path_still_filters_entities(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)
        repo = FakeRepo()
        _cg(repo)._ghc_apply_after_commit_feedback(
            [{"name": "焚天诀", "description": "x", "evidence": "并不存在的原文"}],
            {"character_entries": []}, CONTENT, {"chapter_num": 5}, {"forbidden_settings": []},
        )
        assert repo.cards and len(repo.cards) == 1  # 未新建卡
