"""Prompt 重复增强与代码模式库异常结构回归。"""
from __future__ import annotations

import json

from core.code_pattern_learner import CodePatternLearner
from core.prompt_depth_engineering import PromptDepthEngine


def test_prompt_enhancement_is_idempotent():
    engine = PromptDepthEngine()
    original = "【写作要求与约束】\n请直接输出第1章正文，不要包含 Markdown 标记。"

    once = engine.enhance_prompt(original, 1, 10, {"genre": "科幻"})
    twice = engine.enhance_prompt(once, 1, 10, {"genre": "科幻"})

    marker = "【角色设定：你是一位获奖小说家】"
    negative = "【🚫 绝对禁止的写作方式（反面教材）】"
    reinforcement = "【⚠️ 指令强化（必须遵守）】"
    assert twice.count(marker) == 1
    assert twice.count(negative) == 1
    assert twice.count(reinforcement) == 1
    assert twice == once


def test_prompt_enhancement_keeps_user_priority_and_chapter_number():
    engine = PromptDepthEngine()

    result = engine.enhance_prompt("请直接输出第7章正文", 7, 20, {"genre": "悬疑"})

    assert "第7章" in result
    assert "悬疑" in result
    assert "用户当前明确要求" in result
    assert "核心设定与人物一致性" in result


def test_multiple_writing_requirement_sections_get_one_negative_block():
    engine = PromptDepthEngine()
    original = "【写作要求A】\n保留甲\n\n【写作要求B】\n保留乙"

    result = engine.enhance_prompt(original, 1, 10, {"genre": "科幻"})

    negative = "【🚫 绝对禁止的写作方式（反面教材）】"
    assert result.count(negative) == 1
    assert "【写作要求A】\n保留甲" in result
    assert "【写作要求B】\n保留乙" in result


def test_pattern_library_non_object_json_is_backed_up(tmp_path):
    pattern_file = tmp_path / "data" / "self_awareness" / "code_fix_patterns.json"
    pattern_file.parent.mkdir(parents=True)
    pattern_file.write_text(json.dumps([]), encoding="utf-8")

    learner = CodePatternLearner(str(tmp_path))

    assert learner.patterns == []
    backups = list(pattern_file.parent.glob("code_fix_patterns.json.corrupt-*"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8")) == []


def test_pattern_library_skips_non_dict_and_unknown_fields(tmp_path):
    pattern_file = tmp_path / "data" / "self_awareness" / "code_fix_patterns.json"
    pattern_file.parent.mkdir(parents=True)
    pattern_file.write_text(json.dumps({
        "schema_version": 1,
        "patterns": ["bad", {"problem_type": "syntax_error", "unknown": "x"}],
    }), encoding="utf-8")

    learner = CodePatternLearner(str(tmp_path))

    assert len(learner.patterns) == 1
    assert learner.patterns[0].problem_type == "syntax_error"
    assert learner.get_statistics()["total_patterns"] == 1
