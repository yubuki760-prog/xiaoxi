"""测试：core.intent_analyzer 非祈使语气下压闸门（B9.5 附加项② · 2026-10-19）。

守住「假设/否定/引用/停止」口吻下的执行意图不得落地（防"提及即操作"）：
  · 强假设/否定/引用标记 + 主意图∈执行类 → 确定性降级 chat（零 LLM）；
  · 祈使指令（含裸问号催促）不受影响，仍保留执行意图；
  · 标记拆分后 is_imperative_command 行为与拆分前逐字等价。
"""
from core.intent_analyzer import (
    IntentAnalyzer,
    _ai_apply_nonimperative_guard,
    _is_strong_hypothetical,
    is_imperative_command,
)
from core.writing_project_planner import WritingPlanner


def _allowed_with_execution():
    return list(IntentAnalyzer.STATE_INTENT_MATRIX["outline_generated"])


def test_strong_hypothetical_execution_demoted_to_chat():
    a = IntentAnalyzer()
    out = _ai_apply_nonimperative_guard(
        a, "假如让你生成大纲，你会怎么设计？", _allowed_with_execution(),
        "outline_generation", 0.43, "R:0.30, L:0.50, F:0.00")
    assert out[0] == "chat", out
    assert out[1] >= 0.6, "下压后置信度须≥阈值，避免误触澄清链"


def test_imperative_command_keeps_execution_intent():
    a = IntentAnalyzer()
    out = _ai_apply_nonimperative_guard(
        a, "快点写第三章", _allowed_with_execution(),
        "chapter_writing", 0.8, "x")
    assert out[0] == "chapter_writing", out


def test_bare_question_mark_does_not_demote():
    # 裸问号是弱标记：不得把"快点写行不行？"这类催促使令误降为 chat（对齐 LLM 铁律9）
    a = IntentAnalyzer()
    out = _ai_apply_nonimperative_guard(
        a, "快点写行不行？", _allowed_with_execution(),
        "chapter_writing", 0.8, "x")
    assert out[0] == "chapter_writing", out


def test_marker_split_preserves_is_imperative_command():
    # 拆分后 is_imperative_command 行为不变（裸问号仍判非祈使、强假设判非祈使）
    assert is_imperative_command("快点写行不行？") is False
    assert is_imperative_command("快点写行不行") is True
    assert is_imperative_command("假如让你生成大纲") is False
    assert is_imperative_command("生成大纲") is True


def test_strong_hypothetical_detection():
    assert _is_strong_hypothetical("假如让你生成大纲") is True
    assert _is_strong_hypothetical("如果把主角改成女性，剧情会不会更好？") is True
    assert _is_strong_hypothetical("先别写！停！") is True
    assert _is_strong_hypothetical("快点写行不行？") is False
    assert _is_strong_hypothetical("生成大纲") is False


def test_writing_signal_object_anchor_keeps_non_creation_requests_out_of_book_route():
    planner = WritingPlanner()
    cases = [
        [],
        [{"role": "assistant", "content": "帮我写一部小说"}],
        [{"role": "user", "content": "帮我写一份辞职信"}],
        [{"role": "user", "content": "帮我写报告，再查一下天气"}],
        [{"role": "user", "content": "帮我写第三章正文"}],
    ]
    for messages in cases:
        result = planner.detect_writing_signal(messages)
        assert result["strength"] == "NONE", messages
        assert result["composite_score"] == 0.0, messages
        assert result["explicit_matches"] == [], messages
        assert result["implicit_matches"] == [], messages


def test_writing_signal_match_lists_and_scores_remain_stable():
    planner = WritingPlanner()
    cases = [
        ("帮我写一部小说", "EXPLICIT", 0.8,
         ["帮我写(?:一|部|本|篇|个)", "写(?:一|部|本|篇|个).*小说", "写一部"], []),
        ("主角叫林默，故事发生在一座山城", "IMPLICIT", 0.2, [],
         ["主角叫", "故事发生在"]),
        ("世界观很宏大", "NONE", 0.1, [], ["世界观"]),
        ("我想写一本100万字的悬疑小说", "EXPLICIT", 0.9,
         ["我想写(?:一|部|本|篇|个)", "写(?:一|部|本|篇|个).*小说", "写一本"], []),
        ("帮我写报告，再创建一个悬疑小说项目", "EXPLICIT", 0.3,
         ["创建.*小说"], []),
    ]
    for text, strength, score, explicit, implicit in cases:
        result = planner.detect_writing_signal([{"role": "user", "content": text}])
        assert result["strength"] == strength, text
        assert result["composite_score"] == score, text
        assert result["explicit_matches"] == explicit, text
        assert result["implicit_matches"] == implicit, text
