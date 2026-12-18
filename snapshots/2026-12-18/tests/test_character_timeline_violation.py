# tests/test_character_timeline_violation.py
"""P2-4 生成后违规扫描契约测试。

覆盖：已失效资产被使用告警、软退场不告警、寻回后不告警、用户否决词告警、
无违规零噪音、配置开关。
"""
import core.chapter_generator as cg_module
from core.chapter_generator import ChapterGenerator


class FakeRepo:
    def __init__(self, cards):
        self.cards = cards

    def list_cards(self):
        return self.cards


def _card(name, lifecycle=None, stages=None):
    assets = {"stages": stages or [], "entries": []}
    if lifecycle is not None:
        assets["lifecycle"] = lifecycle
    return {"name": name, "card_id": name, "character_assets": assets}


def _cg(repo):
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


class TestViolationScan:
    def test_destroyed_asset_used_warns(self):
        repo = FakeRepo([_card("李默", lifecycle=[
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
        ])])
        violations = _cg(repo)._ghc_scan_character_violations(
            "李默举起青锋剑劈下。", repo, 15
        )
        assert len(violations) == 1 and "青锋剑" in violations[0]

    def test_soft_retired_asset_not_warned(self):
        repo = FakeRepo([_card("李默", stages=[
            {"period": "第1章起", "weapons": ["青锋剑"], "skills": []},
            {"period": "第5章起", "weapons": ["断剑"], "skills": []},
        ])])
        assert _cg(repo)._ghc_scan_character_violations("李默举起青锋剑。", repo, 10) == []

    def test_recovered_asset_not_warned(self):
        repo = FakeRepo([_card("李默", lifecycle=[
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
            {"asset": "青锋剑", "status": "reforge", "chapter": 20},
        ])])
        assert _cg(repo)._ghc_scan_character_violations("李默举起青锋剑。", repo, 25) == []

    def test_before_termination_not_warned(self):
        repo = FakeRepo([_card("李默", lifecycle=[
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
        ])])
        assert _cg(repo)._ghc_scan_character_violations("李默举起青锋剑。", repo, 10) == []

    def test_forbidden_term_warns(self):
        repo = FakeRepo([_card("李默")])
        violations = _cg(repo)._ghc_scan_character_violations(
            "李默施展禁术。", repo, 5, forbidden=("禁术",)
        )
        assert len(violations) == 1 and "禁术" in violations[0]

    def test_clean_content_no_noise(self):
        repo = FakeRepo([_card("李默", lifecycle=[
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
        ])])
        assert _cg(repo)._ghc_scan_character_violations("李默握紧断剑。", repo, 15) == []

    def test_disabled_switch_no_scan(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_ENABLED", False)
        repo = FakeRepo([_card("李默", lifecycle=[
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
        ])])
        assert _cg(repo)._ghc_scan_character_violations("李默举起青锋剑。", repo, 15) == []
