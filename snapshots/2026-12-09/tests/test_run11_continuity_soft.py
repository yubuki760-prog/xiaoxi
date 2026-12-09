# tests/test_run11_continuity_soft.py
"""run11 弱项批次：章节 prompt 时间跳跃过渡软约束 + 已述事实沿用锚。

依据 test_output/ux_report_run11.md 遗留与下一步（连贯 16/20 扣分项）：
- 章节时间跳跃缺过渡（ch1 末第 7 天 → ch2 第 437 天静默跳变）→ 章节 prompt 加「时间线衔接」软约束，
  要求开篇用一两句交代时间流逝与现状变化；
- 弱不一致 2 条（断联起因叙述 ch1「信号突发丢失」vs ch2「中继器需维修」；种子批次标签 ch1「最后批次」
  vs ch2「第七批次」）→ 「已述事实沿用」锚：前章已确立的事件起因、批次/编号标签原样沿用，不得改写。
"""
from core.chapter_generator import ChapterGenerator


def _cg():
    cg = object.__new__(ChapterGenerator)
    cg.log_callback = lambda *a, **k: None
    cg.project_id = "test_proj"
    return cg


class FakeRepo:
    def list_cards(self):
        return []


class TestContinuitySoftConstraints:
    def test_time_jump_transition_constraint(self):
        """非首章约束块含时间跳跃过渡软约束（开篇交代时间流逝）。"""
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: FakeRepo()
        blocks = []
        cg._ghc_append_core_constraints(blocks, {"core_details": ["最后一批地球种子"]}, chapter_num=2)
        head = blocks[0]
        assert "时间跳跃" in head or "时间线衔接" in head
        assert "交代" in head and "时间流逝" in head
        assert "静默" in head  # 软约束点名禁止静默跳变

    def test_fact_reuse_anchor(self):
        """非首章约束块含已述事实沿用锚（起因/批次标签不得改写）。"""
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: FakeRepo()
        blocks = []
        cg._ghc_append_core_constraints(blocks, {"core_details": ["最后一批地球种子"]}, chapter_num=2)
        head = blocks[0]
        assert "沿用" in head
        assert "起因" in head
        assert "批次" in head
        assert "不得改写" in head or "原样沿用" in head

    def test_first_chapter_has_no_continuity_block(self):
        """首章无前章可衔接，不注入衔接块。"""
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: FakeRepo()
        blocks = []
        cg._ghc_append_core_constraints(blocks, {"core_details": ["最后一批地球种子"]}, chapter_num=1)
        assert "时间跳跃" not in blocks[0] and "事实沿用" not in blocks[0]

    def test_continuity_block_soft_wording(self):
        """软措辞：衔接/沿用为要求而非禁令，不与【绝对禁令】混同。"""
        cg = _cg()
        cg._ghc_resolve_setting_repo = lambda: FakeRepo()
        blocks = []
        cg._ghc_append_core_constraints(blocks, {"core_details": ["x"]}, chapter_num=3)
        head = blocks[0]
        assert "软约束" in head
