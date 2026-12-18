# tests/test_character_assets_p1.py
"""P1 character_assets：角色×时期×武器/技能结构 + seed→canon 升级 + 用户一票否决拒收 + 资产库注入 prompt。

依据 test_output/设计_设定卡权威与反哺闭环_20261203.md §4：
- 角色卡内嵌 character_assets: {stages:[{period,weapons,skills,source}]}，period 按章节号粗分期；
- 种子默认 pending（source="seed"）；同一资产跨 ≥2 个 stage 复现 → 升 canon（L2 硬约束）；
- 只增不改：既有 stage 只追加不改写；用户一票否决（forbidden）命中即拒收；
- 资产库注入章节 prompt 软措辞「可用装备与技能库」，不硬禁新装备。
"""
from core.ai_controller import _extract_setting_veto, _merge_user_decisions_into_spec
from core.chapter_generator import (
    ChapterGenerator,
    _asset_stage_start,
    _merge_asset_seed,
    _normalize_asset_stages,
)


def _cg():
    cg = object.__new__(ChapterGenerator)
    cg.log_callback = lambda *a, **k: None
    cg.project_id = "test_proj"
    return cg


class FakeRepo:
    """最小设定卡仓库替身：list_cards / add_card / update_assets。"""

    def __init__(self, existing=None):
        self.cards = list(existing or [])
        self.added = []
        self.updated = []

    def list_cards(self):
        return list(self.cards)

    def add_card(self, card):
        self.cards.append(card)
        self.added.append(card)

    def update_assets(self, card_id, assets):
        for card in self.cards:
            if card.get("card_id") == card_id or card.get("name") == card_id:
                card["character_assets"] = assets
                self.updated.append((card_id, assets))
                return True
        return False


class TestStageStructure:
    def test_stage_shape_and_seed_pending(self):
        ent = {"name": "林风", "role": "剑客", "description": "手持青锋剑，会御风术"}
        card = _cg()._build_feedback_card(ent, 3)
        assets = card.get("character_assets")
        assert isinstance(assets, dict), card
        assert isinstance(assets.get("stages"), list), card
        stage = assets["stages"][0]
        assert stage.get("character") == "林风"
        assert stage.get("source_chapter") == 3
        assert stage.get("period") == "第3章起"
        # 种子默认 pending
        assert stage.get("source") == "seed"
        assert isinstance(stage.get("weapons"), list)
        assert isinstance(stage.get("skills"), list)

    def test_stage_start_parses_period(self):
        assert _asset_stage_start("第3章起") == 3
        assert _asset_stage_start("驻站初期（第1-3章）") == 1
        assert _asset_stage_start("全书") == 0

    def test_normalize_accepts_legacy_list(self):
        stages = _normalize_asset_stages(
            [{"character": "林风", "period": "第1章起", "weapons": ["剑"], "skills": [], "source_chapter": 1}]
        )
        assert len(stages) == 1
        assert stages[0]["weapons"] == ["剑"]
        assert stages[0]["source"] == "seed"

    def test_normalize_accepts_delimited_asset_strings(self):
        stages = _normalize_asset_stages([{
            "period": "第3章起",
            "weapons": "青锋剑, 短刀",
            "skills": ["御风术、剑法"],
        }])
        assert stages is not None
        assert stages[0]["weapons"] == ["青锋剑", "短刀"]
        assert stages[0]["skills"] == ["御风术", "剑法"]


class TestSeedToCanonUpgrade:
    def test_recurrence_promotes_canon(self):
        existing = {"stages": [{"period": "第1章起", "weapons": ["青锋剑"], "skills": [], "source": "seed"}]}
        new_stage = {"period": "第5章起", "character": "林风", "weapons": ["青锋剑"], "skills": [], "source_chapter": 5}
        merged, promoted, _rejected = _merge_asset_seed(existing, new_stage)
        assert "青锋剑" in promoted
        assert all(st["source"] == "canon" for st in merged["stages"] if "青锋剑" in st["weapons"])

    def test_one_time_asset_stays_seed(self):
        existing = {"stages": [{"period": "第1章起", "weapons": ["短刀"], "skills": [], "source": "seed"}]}
        new_stage = {"period": "第5章起", "weapons": ["长枪"], "skills": [], "source_chapter": 5}
        merged, promoted, _ = _merge_asset_seed(existing, new_stage)
        assert promoted == []
        assert all(st["source"] == "seed" for st in merged["stages"])


class TestAppendOnlyAndVeto:
    def test_append_only_never_rewrites(self):
        existing = {"stages": [{"period": "第1章起", "weapons": ["剑"], "skills": ["御风"], "source": "seed"}]}
        new_stage = {"period": "第9章起", "weapons": ["刀"], "skills": [], "source_chapter": 9}
        merged, _, _ = _merge_asset_seed(existing, new_stage)
        first = merged["stages"][0]
        assert first["weapons"] == ["剑"]
        assert first["skills"] == ["御风"]  # 旧 stage 原样
        assert len(merged["stages"]) == 2

    def test_same_period_appends_missing_only(self):
        existing = {"stages": [{"period": "第3章起", "weapons": ["剑"], "skills": [], "source": "seed"}]}
        new_stage = {"period": "第3章起", "weapons": ["刀", "剑"], "skills": [], "source_chapter": 3}
        merged, _, _ = _merge_asset_seed(existing, new_stage)
        assert len(merged["stages"]) == 1
        assert merged["stages"][0]["weapons"] == ["剑", "刀"]  # 不重复不覆盖

    def test_merge_splits_delimited_new_assets(self):
        new_stage = {
            "period": "第5章起", "weapons": "青锋剑, 短刀", "skills": "御风术",
        }
        merged, _, _ = _merge_asset_seed({"stages": []}, new_stage)
        assert merged["stages"][0]["weapons"] == ["青锋剑", "短刀"]
        assert merged["stages"][0]["skills"] == ["御风术"]

    def test_veto_rejects_matching_asset(self):
        new_stage = {"period": "第5章起", "weapons": ["青锋剑", "短刀"], "skills": [], "source_chapter": 5}
        merged, _, rejected = _merge_asset_seed({"stages": []}, new_stage, forbidden=("这把剑",))
        assert "青锋剑" in rejected  # 「剑」核词命中一票否决
        assert "短刀" in merged["stages"][0]["weapons"]
        assert "青锋剑" not in merged["stages"][0]["weapons"]


class TestFeedbackMergeIntoExisting:
    def test_same_name_merges_assets_and_upgrades(self):
        original = {
            "name": "林风", "card_id": "char_lin", "summary": "剑客", "content": "剑客",
            "character_assets": {"stages": [
                {"period": "第1章起", "character": "林风", "weapons": ["青锋剑"], "skills": [], "source": "seed", "source_chapter": 1}]},
        }
        repo = FakeRepo([original])
        res = _cg()._ghc_feedback_new_settings(
            [{"name": "林风", "role": "剑客", "description": "手持青锋剑，会御风术"}], 5, repo
        )
        assert res["conflicts"] == []
        assert repo.added == []
        assert repo.updated, "同名合并未写回"
        stages = repo.updated[0][1]["stages"]
        assert len(stages) == 2
        assert any(st["source"] == "canon" for st in stages), stages  # 跨期复现升级 canon

    def test_veto_forbidden_terms_rejected_at_feedback(self):
        repo = FakeRepo()
        res = _cg()._ghc_feedback_new_settings(
            [{"name": "林风", "role": "剑客", "description": "手持青锋剑"}], 5, repo,
            forbidden=("这把剑",),
        )
        assert "林风" in res["added"]  # 卡照建
        stages = repo.added[0]["character_assets"]["stages"]
        assert all("青锋剑" not in st["weapons"] for st in stages), stages  # 否决资产拒收


class TestAssetLibraryPrompt:
    def test_prompt_block_soft_wording(self):
        repo = FakeRepo([{
            "name": "林望舒", "card_type": "character", "summary": "宇航员", "content": "宇航员",
            "character_assets": {"stages": [
                {"period": "第1章起", "character": "林望舒", "weapons": ["水培铲"], "skills": ["EC值调配"], "source": "seed"},
                {"period": "第4章起", "character": "林望舒", "weapons": [], "skills": ["应急无土栽培"], "source": "seed"}]},
        }])
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: repo
        block = cg._ghc_build_asset_library_block(5)
        assert "可用装备与技能库" in block
        assert "应急无土栽培" in block  # 第4章起 stage 为当前期
        assert "水培铲" not in block  # 第1章起 stage 不混入当前期
        assert "自动登记" in block
        assert "不禁止" in block  # 软措辞，不硬禁新装备

    def test_prompt_block_empty_when_no_assets(self):
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: FakeRepo()
        assert cg._ghc_build_asset_library_block(5) == ""

    def test_constraints_block_includes_asset_library(self):
        repo = FakeRepo([{
            "name": "林望舒", "card_type": "character", "summary": "宇航员", "content": "宇航员",
            "character_assets": {"stages": [
                {"period": "第1章起", "character": "林望舒", "weapons": ["水培铲"], "skills": [], "source": "seed"}]},
        }])
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: repo
        blocks = []
        cg._ghc_append_core_constraints(blocks, {"core_details": ["最后一批种子"]}, chapter_num=1)
        joined = "\n".join(blocks)
        assert "可用装备与技能库" in joined


class TestUserVetoExtraction:
    def test_veto_head_phrase(self):
        assert _extract_setting_veto("没有这把剑") == "这把剑"

    def test_veto_tail_phrase(self):
        assert _extract_setting_veto("这把剑不存在") == "这把剑"

    def test_non_veto_ignored(self):
        assert _extract_setting_veto("他没有说话") is None
        assert _extract_setting_veto("孤独感来自通讯中断") is None

    def test_veto_flows_into_forbidden_settings(self):
        spec = {}
        _merge_user_decisions_into_spec(None, spec, "没有这把剑")
        forbidden = spec.get("forbidden_settings") or []
        assert any("剑" in str(e) for e in forbidden), forbidden


class TestSettingCardAssetsField:
    def test_character_card_gets_assets_field(self):
        from core.setting_card_manager import SettingCardManager
        scm = object.__new__(SettingCardManager)
        card = scm._build_base_card({}, "剑客", "林风", "character", "character", False)
        assert card.get("character_assets") == {"stages": []}
        card2 = scm._build_base_card(
            {"character_assets": {"stages": [{"period": "全书"}]}},
            "剑客", "林风", "character", "character", False)
        assert card2["character_assets"]["stages"]

    def test_non_character_card_has_no_assets_field(self):
        from core.setting_card_manager import SettingCardManager
        scm = object.__new__(SettingCardManager)
        card = scm._build_base_card({}, "产粮地", "灵田", "location", "location", False)
        assert "character_assets" not in card
