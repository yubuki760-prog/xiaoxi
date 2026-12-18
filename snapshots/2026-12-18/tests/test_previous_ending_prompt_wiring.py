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
    assert "上章末尾短线索" in prompt
    assert "上章结尾原文" not in prompt
    assert prompt.count("沈薇把地址写在背面") == 1


def test_long_previous_ending_is_not_injected_as_copyable_prose(tmp_path):
    from core.chapter_continuity_brief import render_previous_chapter_brief

    repeated_scene = "随着她的手指落下，警报声响彻工厂。" * 30
    block = render_previous_chapter_brief(
        {"last_chapter_ending": repeated_scene}, project_dir=str(tmp_path), previous=1,
    )
    assert "前章连续性缺口" in block
    assert "随着她的手指落下" not in block
    assert "不得重演前章结尾" in block


def test_empty_or_non_string_ending_does_not_add_fake_context():
    generator = _prompt_generator()
    prompt = generator._build_chapter_prompt(
        2, {"genre": "都市", "project_dir": ""},
        {"last_chapter_ending": None}, None, {"summary": "继续调查"},
    )
    assert "上章结尾原文（供精确衔接" not in prompt
