# tests/test_character_timeline_extract.py
"""P2-2 角色动态档案提取落盘契约测试。

覆盖：证据锚校验（反幻觉）、用户否决拒收、重复/冲突处理、lifecycle 追加、
未知角色拒收、单章条数上限、超限裁剪归档、配置开关、旧卡兼容。
"""
import pytest

import core.chapter_generator as cg_module
from core.chapter_generator import ChapterGenerator


@pytest.fixture(autouse=True)
def _disable_verify(monkeypatch):
    """P2-2 测试只验提取落盘，不触发 P2-5a 的二次 LLM 校验。"""
    monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)

CHAPTER_TEXT = (
    "李默握紧青锋剑冲向魔将。青锋剑应声崩断，他只握着半截断剑。"
    "苏晚在阵后低声道：信号突发丢失，我们与外界断联了。"
)


class FakeRepo:
    def __init__(self, cards):
        self.cards = cards
        self.updated = {}

    def list_cards(self):
        return self.cards

    def update_assets(self, card_id, assets):
        self.updated[card_id] = assets
        for card in self.cards:
            if card.get("card_id") == card_id or card.get("name") == card_id:
                card["character_assets"] = assets
        return True


def _cg():
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


def _card(name="李默", card_id="card_limo", assets=None):
    return {
        "name": name,
        "card_id": card_id,
        "character_assets": assets if assets is not None else {"stages": []},
    }


def _raw(content, evidence, **extra):
    payload = {"character": "李默", "type": "成长", "content": content, "evidence": evidence}
    payload.update(extra)
    return payload


class TestEvidenceAnchor:
    def test_rejects_when_evidence_not_in_text(self):
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("李默觉醒剑意", "这句原文不存在")], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["rejected"]) == 1
        assert stats["added"] == []
        assert repo.updated == {}

    def test_rejects_without_evidence(self):
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [{"character": "李默", "type": "成长", "content": "无证据条目"}], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["rejected"]) == 1
        assert repo.updated == {}

    def test_accepts_when_evidence_present(self):
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("青锋剑崩断，李默只余断剑", "青锋剑应声崩断")], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["added"]) == 1
        written = repo.updated["card_limo"]["entries"]
        assert len(written) == 1
        assert written[0]["chapter_start"] == 5
        assert written[0]["source"] == "seed"

    def test_keeps_stages_untouched(self):
        repo = FakeRepo([_card(assets={"stages": [{"period": "第1章起", "weapons": ["青锋剑"], "skills": []}]})])
        _cg()._ghc_feedback_character_entries(
            [_raw("青锋剑崩断", "青锋剑应声崩断")], CHAPTER_TEXT, 5, repo
        )
        assert repo.updated["card_limo"]["stages"][0]["weapons"] == ["青锋剑"]


class TestVetoAndMatching:
    def test_forbidden_term_rejects(self):
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("李默使用禁术", "李默握紧青锋剑")], CHAPTER_TEXT, 5, repo,
            forbidden=("禁术",),
        )
        assert len(stats["rejected"]) == 1
        assert repo.updated == {}

    def test_unknown_character_rejects(self):
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("路人甲出现", "李默握紧青锋剑", character="路人甲")], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["rejected"]) == 1
        assert repo.updated == {}


class TestDedupAndConflict:
    def test_duplicate_skipped(self):
        existing = [{"type": "成长", "content": "青锋剑崩断，李默只余断剑", "character": "李默", "chapter_start": 5}]
        repo = FakeRepo([_card(assets={"stages": [], "entries": existing})])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("青锋剑崩断，李默只余断剑", "青锋剑应声崩断")], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["duplicates"]) == 1
        assert repo.updated == {}

    def test_conflict_kept_and_marked(self):
        existing = [{"type": "因果", "content": "断联起因是信号突发丢失", "character": "李默", "chapter_start": 2}]
        repo = FakeRepo([_card(assets={"stages": [], "entries": existing})])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("断联起因是中继器损坏需维修", "信号突发丢失", type="因果")], CHAPTER_TEXT, 5, repo
        )
        assert len(stats["conflicts"]) == 1
        entries = repo.updated["card_limo"]["entries"]
        assert len(entries) == 2
        assert any(e["link_status"] == "conflict" for e in entries)


class TestLifecycleAndLimits:
    def test_lifecycle_appended_with_chapter(self):
        repo = FakeRepo([_card()])
        raw = _raw(
            "青锋剑崩断，李默只余断剑", "青锋剑应声崩断",
            lifecycle=[{"asset": "青锋剑", "kind": "weapon", "status": "损毁", "reason": "被魔将震断"}],
        )
        stats = _cg()._ghc_feedback_character_entries([raw], CHAPTER_TEXT, 5, repo)
        events = repo.updated["card_limo"]["lifecycle"]
        assert len(events) == 1
        assert events[0]["status"] == "destroyed"
        assert events[0]["chapter"] == 5
        assert stats["lifecycle"] == ["青锋剑"]

    def test_per_chapter_cap(self):
        repo = FakeRepo([_card()])
        raws = [_raw(f"李默事件{i}", "李默握紧青锋剑") for i in range(9)]
        _cg()._ghc_feedback_character_entries(raws, CHAPTER_TEXT, 5, repo)
        assert len(repo.updated["card_limo"]["entries"]) == 5

    def test_trim_archives_overflow(self):
        existing = [
            {"type": "成长", "content": f"旧事件{i}", "character": "李默", "chapter_start": i * 2, "chapter_end": i * 2}
            for i in range(120)
        ]
        repo = FakeRepo([_card(assets={"stages": [], "entries": existing})])
        _cg()._ghc_feedback_character_entries(
            [_raw("新事件收尾", "李默握紧青锋剑")], CHAPTER_TEXT, 500, repo
        )
        assets = repo.updated["card_limo"]
        assert len(assets["entries"]) <= 120
        assert len(assets["archived_entries"]) >= 1
        assert assets["entries"][-1]["content"] == "新事件收尾"

    def test_disabled_switch_no_write(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_ENABLED", False)
        repo = FakeRepo([_card()])
        stats = _cg()._ghc_feedback_character_entries(
            [_raw("青锋剑崩断", "青锋剑应声崩断")], CHAPTER_TEXT, 5, repo
        )
        assert stats["added"] == []
        assert repo.updated == {}
