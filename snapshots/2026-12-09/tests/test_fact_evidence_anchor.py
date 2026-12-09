# tests/test_fact_evidence_anchor.py
"""P2-5c 伏笔/时间线/因果链/场景变更证据锚契约测试。"""
from core import character_timeline_entries as t
from core.chapter_generator import ChapterGenerator

CONTENT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断，他只握着半截断剑。\n苏晚低声道：信号丢失了。"


class TestFilterClaims:
    def test_keeps_valid_evidence(self):
        items = [{"event": "剑断", "evidence": "青锋剑应声崩断"}]
        assert len(t.filter_claims_by_evidence(items, CONTENT)) == 1

    def test_drops_invalid_evidence(self):
        items = [{"event": "剑断", "evidence": "并不存在的原文"}]
        assert t.filter_claims_by_evidence(items, CONTENT) == []

    def test_keeps_claim_without_evidence(self):
        items = [{"event": "剑断"}]
        assert len(t.filter_claims_by_evidence(items, CONTENT)) == 1

    def test_ignores_non_dict(self):
        assert t.filter_claims_by_evidence(["字符串", None], CONTENT) == []

    def test_whitespace_tolerant(self):
        items = [{"event": "剑断", "evidence": "青锋剑 应声崩断"}]
        assert len(t.filter_claims_by_evidence(items, CONTENT)) == 1


class TestAnchorFacts:
    def test_filters_all_fact_keys(self):
        facts = {
            "entities": [{"name": "青锋剑"}],
            "hooks": [{"name": "断剑之谜", "evidence": "青锋剑应声崩断"}, {"name": "假伏笔", "evidence": "无此原文"}],
            "timeline_events": [{"event": "剑断", "evidence": "无此原文"}],
            "causality_links": [{"cause": "剑断", "effect": "主角重伤", "evidence": "青锋剑应声崩断"}],
            "scene_updates": [{"scene_name": "战场", "evidence": "无此原文"}],
        }
        out = ChapterGenerator._ghc_anchor_facts(facts, CONTENT)
        assert len(out["hooks"]) == 1
        assert out["timeline_events"] == []
        assert len(out["causality_links"]) == 1
        assert out["scene_updates"] == []
        assert out["entities"] == facts["entities"]  # 非锚定键原样保留

    def test_non_dict_input_passthrough(self):
        assert ChapterGenerator._ghc_anchor_facts(None, CONTENT) is None

    def test_missing_keys_tolerated(self):
        out = ChapterGenerator._ghc_anchor_facts({"hooks": "not-a-list"}, CONTENT)
        assert out["hooks"] == "not-a-list"

    def test_world_rules_and_location_evidence(self):
        facts = {
            "world_rules": "剑修可御剑飞行",
            "world_rules_evidence": "并不存在的原文",
            "location": "青云山",
            "location_evidence": "李默握紧青锋剑",
        }
        out = ChapterGenerator._ghc_anchor_facts(facts, CONTENT)
        assert out["world_rules"] is None  # 证据不符 → 降级 null
        assert out["location"] == "青云山"  # 证据成立 → 保留

    def test_world_rules_without_evidence_kept(self):
        out = ChapterGenerator._ghc_anchor_facts({"world_rules": "新规则"}, CONTENT)
        assert out["world_rules"] == "新规则"
