"""对白引号跨段错位必须进入正文完整性反馈。"""
from core.prose_text_signals import mechanical_acceptance_issues


def test_closing_quote_stranded_at_next_paragraph_is_reported():
    text = "“我不知道。\n\n”林照耳重复了一遍，声音很低。"
    issues = mechanical_acceptance_issues(text)
    assert any("引号跨段错位" in item for item in issues)
    assert any("我不知道" in item for item in issues)


def test_normal_separate_dialogue_paragraphs_are_not_flagged():
    text = (
        "“第一段台词。”\n\n"
        "沈薇看着他。\n\n"
        "“第二段台词。”\n\n"
        "“第三段台词。”"
    )
    assert not any("引号跨段错位" in item for item in mechanical_acceptance_issues(text))


def test_real_chapter_six_stranded_quote_is_detected():
    from pathlib import Path

    path = Path(
        "novel_projects/近未来都市悬疑_作品_04aa1928ff9c/"
        "02_章节/第006章/正文.md"
    )
    if not path.is_file():
        return
    issues = mechanical_acceptance_issues(path.read_text(encoding="utf-8"))
    assert any("引号跨段错位" in item and "我不知道" in item for item in issues)
