"""智能截断选择后必须保持原文顺序，重复段落也不能颠倒因果。"""

from core.context_text_processing_mixin import ContextTextProcessingMixin


def test_duplicate_paragraphs_do_not_reorder_selected_context():
    text = "冲突开场甲\n冲突中间乙\n冲突开场甲\n这是一段很长的没有关键词的过渡内容用于被截断"

    result = ContextTextProcessingMixin._smart_truncate(text, 14, ["冲突"])

    assert result.startswith("冲突开场甲\n冲突中间乙")
    assert result.count("冲突开场甲") == 1


def test_unique_paragraphs_keep_original_order():
    text = "开场冲突\n无关键词过渡段\n结尾冲突"

    result = ContextTextProcessingMixin._smart_truncate(text, 12, ["冲突"])

    assert result.startswith("开场冲突")
    assert "结尾冲突" in result
