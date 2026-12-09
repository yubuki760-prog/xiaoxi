# tests/test_f11_setting_feedback.py
"""F11 章节新设定反哺设定卡：只增不改 + 冲突报警 + 角色×时期×武器/技能种子。

红线：新设定只追加、不改写既有卡；与既有设定冲突时报警并保留原卡；
角色卡挂 character_assets 结构种子（character/period/weapons/skills/source_chapter）。
"""
from core.chapter_generator import ChapterGenerator


def _cg():
    cg = object.__new__(ChapterGenerator)
    cg.log_callback = lambda *a, **k: None  # 绕过 __init__，补齐其设置的日志回调属性
    cg.project_id = "test_proj"
    return cg


class FakeRepo:
    """最小设定卡仓库替身：模拟 add_card 落盘 + 既有卡查询。"""

    def __init__(self, existing=None):
        self.cards = list(existing or [])
        self.added = []

    def list_cards(self):
        return list(self.cards)

    def add_card(self, card):
        self.cards.append(card)
        self.added.append(card)


class TestCharacterAssetsSeed:
    def test_seed_structure(self):
        ent = {"name": "林风", "role": "剑客", "description": "手持青锋剑，会御风术"}
        card = _cg()._build_feedback_card(ent, 3)
        assets = card.get("character_assets")
        # 规格演进（设计 §4.1）：list 形态 → {"stages":[…]} 角色×时期结构
        assert isinstance(assets, dict) and isinstance(assets.get("stages"), list), card
        assert assets["stages"], card
        seed = assets["stages"][0]
        assert seed.get("character") == "林风"
        assert seed.get("source_chapter") == 3
        assert "period" in seed
        assert isinstance(seed.get("weapons"), list)
        assert isinstance(seed.get("skills"), list)

    def test_weapons_and_skills_extracted(self):
        ent = {"name": "林风", "role": "剑客", "description": "手持青锋剑，会御风术"}
        card = _cg()._build_feedback_card(ent, 3)
        seed = card["character_assets"]["stages"][0]
        joined = "".join(seed["weapons"]) + "".join(seed["skills"])
        assert "剑" in joined or "御风" in joined, seed


class TestAppendOnlyNoOverwrite:
    def test_new_setting_appended(self):
        repo = FakeRepo()
        res = _cg()._ghc_feedback_new_settings(
            [{"name": "灵田", "role": "道具", "description": "能种灵菜"}], 2, repo
        )
        assert "灵田" in res["added"]
        assert len(repo.added) == 1

    def test_conflict_alarms_and_keeps_original(self):
        original = {"name": "灵田", "summary": "只能种普通菜", "content": "只能种普通菜"}
        repo = FakeRepo([original])
        res = _cg()._ghc_feedback_new_settings(
            [{"name": "灵田", "role": "道具", "description": "能种灵菜，亩产万斤"}], 2, repo
        )
        # 冲突：报警，不改写（只增不改），原卡保留
        assert "灵田" in res["conflicts"]
        assert repo.added == []
        assert repo.cards[0]["summary"] == "只能种普通菜"

    def test_identical_setting_no_conflict(self):
        original = {"name": "灵田", "summary": "能种灵菜", "content": "能种灵菜"}
        repo = FakeRepo([original])
        res = _cg()._ghc_feedback_new_settings(
            [{"name": "灵田", "role": "道具", "description": "能种灵菜"}], 2, repo
        )
        assert res["conflicts"] == []
        assert repo.added == []
