"""章节生成验证外迁规则的行为契约。"""

from core.chapter_generation_validation_support import (
    critic_for_content,
    minimum_content_words,
    rewritten_paragraph,
    short_content_error,
)


def test_rewritten_paragraph_rejects_short_result_and_unwraps_json():
    response = {"success": True, "content": '{"text": "完整的新段落"}'}
    parsed = {"text": "重写后的完整段落，保留所有有效事实、人物关系、信息边界与动作细节，不再重复解释。" * 2}
    result = rewritten_paragraph(response, "原段落" * 20, lambda _text: parsed)
    assert result == parsed["text"]
    assert rewritten_paragraph({"content": "短"}, "原段落" * 20, None) == "原段落" * 20


def test_candidate_draft_defers_critic_instead_of_running_legacy_twice():
    result = critic_for_content(
        {"_quality_candidate_draft": True, "core_details": ["旧设定"]},
        "正文", {}, lambda *_args: (_ for _ in ()).throw(AssertionError("不得重复 Critic")),
    )
    assert result["evaluation_status"] == "deferred_to_quality_gateway"
    assert result["not_evaluated"] is True


def test_freeform_short_threshold_and_empty_diagnostic_are_preserved():
    assert minimum_content_words(1000, True) == 300
    assert minimum_content_words(1000, False) == 300
    assert minimum_content_words(200, True) == 150
    message = short_content_error("", prompt_length=120)
    assert "完全为空" in message
    assert short_content_error("一二三四五六七八九十十一十二", 0) == "内容过短(14字)"


def test_legacy_critic_only_runs_with_content_and_constraints():
    calls = []

    def runner(content, outline, core, forbidden):
        calls.append(content)
        return {"is_valid": True}

    assert critic_for_content({}, "", {}, runner)["is_valid"] is True
    assert calls == []
    critic_for_content({"core_details": ["主角"]}, "正文", {}, runner)
    assert calls == ["正文"]
