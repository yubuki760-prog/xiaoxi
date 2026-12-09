# tests/test_f10_authority_ranking.py
"""F10 权威分级：用户钦定 > 设定卡存量 > 大纲（仅参考） > 章节自由发挥。

红线：大纲必须降级为"参考"，不得再写"必须严格遵循/严禁写大纲外"这类
把大纲当权威的指令；同时给出显式权威分级文案供 LLM 排序约束。
"""
from core.chapter_generator import ChapterGenerator


def _cg():
    # 绕过 __init__（会拉 LLM/日志依赖），只测纯函数
    return object.__new__(ChapterGenerator)


class TestOutlineIsReferenceNotAuthority:
    def _outline_block(self):
        return _cg()._ghc_build_outline_block(False, "", {"title": "星", "summary": "种菜"}, 1)

    def test_outline_not_mandatory(self):
        block = self._outline_block()
        assert "必须严格遵循" not in block
        assert "严禁写大纲外" not in block

    def test_outline_marked_reference(self):
        assert "参考" in self._outline_block()


class TestAuthorityRanking:
    def test_ranking_order(self):
        text = _cg()._ghc_build_authority_ranking()
        i_user = text.find("钦定")      # 用户钦定设定
        i_card = text.find("设定卡")     # 设定卡存量
        i_outline = text.find("大纲")    # 大纲仅参考
        i_free = text.find("自由")       # 章节自由发挥
        assert -1 not in (i_user, i_card, i_outline, i_free), text
        assert i_user < i_card < i_outline < i_free, text

    def test_ranking_marks_outline_reference(self):
        text = _cg()._ghc_build_authority_ranking()
        # 大纲被明确标注为参考/低于设定卡
        assert "参考" in text
