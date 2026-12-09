"""上章结尾必须直接进入最终正文 prompt，而不是只用于生成摘要。"""
from tests.test_chapter_prompt_weight_reduction import _prompt_generator


def test_authoritative_previous_ending_is_in_final_prompt_once():
    generator = _prompt_generator()
    ending = "【上章结尾原文·衔接参考】\n沈薇把地址写在背面，约好明天档案馆见面。"
    prompt = generator._build_chapter_prompt(
        7, {"genre": "悬疑", "project_dir": ""},
        {"last_chapter_ending": ending}, None,
        {"summary": "核查签字来源", "title": "笔迹"},
    )
    assert "沈薇把地址写在背面" in prompt
    assert "上章结尾原文" in prompt
    assert prompt.count("沈薇把地址写在背面") == 1


def test_empty_or_non_string_ending_does_not_add_fake_context():
    generator = _prompt_generator()
    prompt = generator._build_chapter_prompt(
        2, {"genre": "都市", "project_dir": ""},
        {"last_chapter_ending": None}, None, {"summary": "继续调查"},
    )
    assert "上章结尾原文（供精确衔接" not in prompt
