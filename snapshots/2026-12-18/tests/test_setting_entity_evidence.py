# tests/test_setting_entity_evidence.py
"""P2-5b F11 实体证据锚 + 复用校验闸契约测试。

覆盖：证据回填、T1 证据过滤（有证据但正文找不到则剔除、无证据保留兼容）、
T2 校验丢弃、开关关闭、端到端反哺（过闸才建卡）。
"""
import core.chapter_generator as cg_module
import core.llm_utils as llm_utils
from core.chapter_generator import ChapterGenerator

CONTENT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断，他只握着半截断剑。"


class FakeRepo:
    def __init__(self):
        self.cards = []
        self.added = []

    def list_cards(self):
        return self.cards

    def add_card(self, card):
        self.added.append(card)
        self.cards.append({
            "name": card.get("name", ""),
            "card_id": card.get("name", ""),
            "character_assets": card.get("character_assets") or {},
        })

    def update_assets(self, card_id, assets):
        return True


def _cg(repo):
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    generator._ghc_resolve_setting_repo = lambda: repo
    return generator


def _entity(name, evidence=None, desc="李默的佩剑"):
    entity = {"name": name, "role": "设定", "description": desc}
    if evidence is not None:
        entity["evidence"] = evidence
    return entity


class TestEvidenceHelpers:
    def test_attach_entity_evidence_by_name(self):
        source = [_entity("青锋剑", "青锋剑应声崩断")]
        filtered = [{"name": "青锋剑", "role": "设定", "description": "李默的佩剑"}]
        out = ChapterGenerator._ghc_attach_entity_evidence(filtered, source)
        assert out[0]["evidence"] == "青锋剑应声崩断"

    def test_attach_keeps_existing_evidence(self):
        source = [_entity("青锋剑", "旧证据")]
        filtered = [{"name": "青锋剑", "description": "x", "evidence": "新证据"}]
        assert ChapterGenerator._ghc_attach_entity_evidence(filtered, source)[0]["evidence"] == "新证据"

    def test_attach_matches_renamed_entity_by_containment(self):
        """一致性校验器可能把「青锋剑」改写成「青锋」——互含匹配仍能回填证据。"""
        source = [_entity("青锋剑", "青锋剑应声崩断")]
        filtered = [{"name": "青锋", "role": "设定", "description": "李默的佩剑"}]
        out = ChapterGenerator._ghc_attach_entity_evidence(filtered, source)
        assert out[0]["evidence"] == "青锋剑应声崩断"

    def test_filter_drops_unverifiable_evidence(self):
        entities = [_entity("青锋剑", "青锋剑应声崩断"), _entity("焚天诀", "并不存在的原文")]
        out = ChapterGenerator._ghc_filter_entity_evidence(entities, CONTENT)
        assert [e["name"] for e in out] == ["青锋剑"]

    def test_filter_keeps_legacy_entity_without_evidence(self):
        out = ChapterGenerator._ghc_filter_entity_evidence([_entity("青锋剑")], CONTENT)
        assert len(out) == 1


class TestEntityVerify:
    def test_verify_entity_dropped_by_llm(self, monkeypatch):
        monkeypatch.setattr(
            llm_utils, "llm_call",
            lambda **kwargs: {"success": True, "content": [{"index": 0, "verdict": "drop", "reason": "正文无此设定"}]},
        )
        repo = FakeRepo()
        out = _cg(repo)._ghc_verify_entities([_entity("焚天诀", "青锋剑应声崩断")], CONTENT)
        assert out == []

    def test_verify_skipped_when_switch_off(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)
        called = []
        monkeypatch.setattr(llm_utils, "llm_call", lambda **kwargs: called.append(1) or {"success": True})
        out = _cg(FakeRepo())._ghc_verify_entities([_entity("青锋剑", "青锋剑应声崩断")], CONTENT)
        assert len(out) == 1 and called == []


class TestEndToEnd:
    def test_entity_with_bad_evidence_not_persisted(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)
        repo = FakeRepo()
        _cg(repo)._ghc_apply_after_commit_feedback(
            [_entity("焚天诀", "并不存在的原文")], {"character_entries": []},
            CONTENT, {"chapter_num": 5}, {"forbidden_settings": []},
        )
        assert repo.added == []

    def test_entity_with_good_evidence_persisted(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)
        repo = FakeRepo()
        _cg(repo)._ghc_apply_after_commit_feedback(
            [_entity("青锋剑", "青锋剑应声崩断")], {"character_entries": []},
            CONTENT, {"chapter_num": 5}, {"forbidden_settings": []},
        )
        assert [c["name"] for c in repo.added] == ["青锋剑"]
