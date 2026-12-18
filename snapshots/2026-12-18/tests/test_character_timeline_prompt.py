# tests/test_character_timeline_prompt.py
"""P2-3 角色档案注入契约测试。

覆盖：快照按章过滤、未了因果、已失效资产段（硬终止/恢复后不列）、
关注角色筛选、无角色名兜底、按需检索、token 截断、配置开关、约束块集成。
"""
import core.chapter_generator as cg_module
from core.chapter_generator import ChapterGenerator


class FakeRepo:
    def __init__(self, cards):
        self.cards = cards

    def list_cards(self):
        return self.cards


def _card(name, entries=None, lifecycle=None, stages=None):
    assets = {"stages": stages or [], "entries": entries or []}
    if lifecycle is not None:
        assets["lifecycle"] = lifecycle
    return {"name": name, "card_id": name, "character_assets": assets}


def _cg(repo):
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    generator._ghc_resolve_setting_repo = lambda: repo
    return generator


class TestSnapshotInjection:
    def test_respects_chapter(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "筑基成功", "character": "李默", "chapter_start": 2},
                {"type": "性格", "content": "变得多疑", "character": "李默", "chapter_start": 9},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(3, names=["李默"])
        assert "筑基成功" in block
        assert "变得多疑" not in block

    def test_unresolved_cause_in_block(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "因果", "content": "断联起因之谜未解", "character": "李默", "chapter_start": 2},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(5, names=["李默"])
        assert "未了因果" in block and "断联起因之谜未解" in block

    def test_empty_entries_no_block(self):
        repo = FakeRepo([_card("李默")])
        assert _cg(repo)._ghc_build_character_archive_block(5) == ""

    def test_token_cap(self):
        entries = [
            {"type": "成长", "content": f"第{i}段成长经历描述文字较多用于测试截断", "character": "李默", "chapter_start": i}
            for i in range(1, 40)
        ]
        repo = FakeRepo([_card("李默", entries=entries)])
        block = _cg(repo)._ghc_build_character_archive_block(40, names=["李默"])
        assert len(block) <= 700


class TestTerminatedAssets:
    def test_terminated_listed(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "剑断人伤", "character": "李默", "chapter_start": 12},
            ], lifecycle=[
                {"asset": "青锋剑", "status": "destroyed", "chapter": 12, "reason": "崩断"},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(15, names=["李默"])
        assert "已失效" in block and "青锋剑" in block and "损毁" in block

    def test_recovered_not_listed(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "重铸剑锋", "character": "李默", "chapter_start": 20},
            ], lifecycle=[
                {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
                {"asset": "青锋剑", "status": "reforge", "chapter": 20},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(25, names=["李默"])
        assert "已失效" not in block

    def test_soft_retired_not_listed(self):
        """软退场（后期期段未列出、无终止事件）既不列在役也不进失效段。"""
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "换用断剑", "character": "李默", "chapter_start": 6},
            ], stages=[
                {"period": "第1章起", "weapons": ["青锋剑"], "skills": []},
                {"period": "第5章起", "weapons": ["断剑"], "skills": []},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(10, names=["李默"])
        assert "已失效" not in block
        assert "青锋剑" not in block


class TestSelectionAndRetrieval:
    def test_names_filter_excludes_other_characters(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "李默筑基", "character": "李默", "chapter_start": 2},
            ]),
            _card("苏晚", entries=[
                {"type": "成长", "content": "苏晚结丹", "character": "苏晚", "chapter_start": 2},
            ]),
        ])
        block = _cg(repo)._ghc_build_character_archive_block(5, names=["苏晚"])
        assert "苏晚结丹" in block
        assert "李默筑基" not in block

    def test_fallback_without_names(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "李默筑基", "character": "李默", "chapter_start": 2},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(5)
        assert "李默筑基" in block

    def test_related_retrieval(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "经历", "content": "李默夺得青锋剑", "character": "李默", "chapter_start": 4},
            ])
        ])
        block = _cg(repo)._ghc_build_character_archive_block(
            10, context_text="李默握紧青锋剑迎敌", names=["李默"]
        )
        assert "相关历史" in block and "青锋剑" in block


class TestSwitchAndIntegration:
    def test_disabled_switch_returns_empty(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_ENABLED", False)
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "筑基", "character": "李默", "chapter_start": 2},
            ])
        ])
        assert _cg(repo)._ghc_build_character_archive_block(5, names=["李默"]) == ""

    def test_wired_into_core_constraints(self):
        repo = FakeRepo([
            _card("李默", entries=[
                {"type": "成长", "content": "筑基成功", "character": "李默", "chapter_start": 2},
            ])
        ])
        blocks = []
        _cg(repo)._ghc_append_core_constraints(
            blocks, {"characters": ["李默"], "summary": "青锋剑"}, chapter_num=3
        )
        assert blocks and "角色档案" in blocks[0]
