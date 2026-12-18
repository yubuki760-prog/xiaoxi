from core.text_utils import calculate_text_statistics, split_paragraphs


def test_split_paragraphs_only_splits_on_blank_lines():
    text = "第一段内容。\n第二行仍属第一段。\n\n  第二段内容。  "

    assert split_paragraphs(text) == [
        "第一段内容。\n第二行仍属第一段。",
        "第二段内容。",
    ]


def test_statistics_count_real_paragraphs_not_every_character():
    stats = calculate_text_statistics("第一段内容。\n\n第二段内容。")

    assert stats["paragraph_count"] == 2
    assert stats["sentence_count"] == 2


def test_blank_text_and_whitespace_only_have_no_paragraphs():
    assert split_paragraphs("") == []
    assert split_paragraphs(" \n\t ") == []
