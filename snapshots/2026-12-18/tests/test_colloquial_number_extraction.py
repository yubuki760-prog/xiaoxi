"""F8 回归测试：口语化数字提取（"大概 2 章就行，每章 2000 字左右"）。

背景：run8b UX 实链路测试发现用户口语给出「2 章 × 2000 字」后，提取链两层
（ai_controller._fast_extract_explicit_spec 正则层 / DialogAnalyzer 规则模板层）
全部丢失数字，落回默认 50000 字 ÷ 2500 字 = 20 章。本测试锁定修复后行为：
数字必须被消费，禁止落默认值。

⚠️ 反空壳红线（R3）：全部为真实行为断言，禁止 assert True 充数。
"""

from core.ai_controller import _fast_extract_explicit_spec
from core.dialog_analyzer import DialogAnalyzer
from core.spec_schema import extract_colloquial_counts

USER_PROMPT = (
    "帮我写个短篇小说吧。科幻的，主角是在空间站种菜的宇航员，一个人待了很久，"
    "有点孤独，但最后要是温暖的。大概 2 章就行，每章 2000 字左右。直接开始吧。"
)


class TestExtractColloquialCounts:
    """单一事实源 extract_colloquial_counts 的行为契约。"""

    def test_ux_prompt_extracts_all_three(self):
        counts = extract_colloquial_counts(USER_PROMPT)
        assert counts["total_chapters"] == 2
        assert counts["words_per_chapter"] == 2000
        assert counts["total_word_count"] == 4000  # 2 章 × 2000 字 推导

    def test_per_chapter_words_not_mistaken_for_total(self):
        # "每章 2000 字" 的 2000 是每章字数，绝不能当总字数
        counts = extract_colloquial_counts("每章 2000 字左右")
        assert counts.get("words_per_chapter") == 2000
        assert counts.get("total_word_count") is None

    def test_chapter_reference_not_mistaken_for_total_chapters(self):
        # "第 3 章" 是章节引用，不是章节总数
        counts = extract_colloquial_counts("写到第 3 章就停下来")
        assert "total_chapters" not in counts

    def test_labeled_forms_still_work(self):
        # 标签式（原有快路径行为）不回归
        counts = extract_colloquial_counts("题材：玄幻 总字数：120000 每章字数：3000 共 10 章")
        assert counts["total_word_count"] == 120000
        assert counts["words_per_chapter"] == 3000
        assert counts["total_chapters"] == 10

    def test_wan_and_w_word_count_forms(self):
        assert extract_colloquial_counts("写个 50万字 的长篇")["total_word_count"] == 500000
        assert extract_colloquial_counts("写个 10w字 的")["total_word_count"] == 100000

    def test_derive_chapters_from_total_and_per_chapter(self):
        counts = extract_colloquial_counts("总字数：120000，每章字数：3000")
        assert counts["total_chapters"] == 40

    def test_derive_per_chapter_from_total_and_chapters(self):
        counts = extract_colloquial_counts("共 10 章，总共 20000 字")
        assert counts["words_per_chapter"] == 2000

    def test_empty_input(self):
        assert extract_colloquial_counts("") == {}
        assert extract_colloquial_counts("   ") == {}


class TestFastExtractConsumesNumbers:
    """ai_controller 正则层必须消费口语数字（含"题材："标签提前返回路径）。"""

    def test_ux_prompt(self):
        spec = _fast_extract_explicit_spec(USER_PROMPT)
        assert spec["total_chapters"] == 2
        assert spec["words_per_chapter"] == 2000
        assert spec["total_word_count"] == 4000

    def test_labeled_with_topic_prefix(self):
        # "题材：X" 提前返回路径同样不许丢数字
        spec = _fast_extract_explicit_spec("题材：玄幻 共 10 章 每章字数：3000")
        assert spec["total_chapters"] == 10
        assert spec["words_per_chapter"] == 3000


class TestDialogAnalyzerRules:
    """DialogAnalyzer 规则模板层（LLM 提取失败后的降级层）必须消费口语数字。"""

    def test_ux_prompt_rules_layer(self):
        spec = DialogAnalyzer()._extract_with_rules(USER_PROMPT)
        assert spec["total_chapters"] == 2
        assert spec["words_per_chapter"] == 2000
        assert spec["total_word_count"] == 4000
