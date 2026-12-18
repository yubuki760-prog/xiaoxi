"""冷读强荒诞复核、确定性信号与提示词边界"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.prose_cold_reader import read_prose_cold
from tests.test_prose_cold_read_status import _captured_prompt, _request


def test_strong_absurd_review_is_opt_in_and_covers_five_questions():
    from core.prose_preference_policy import ProseSettings

    default_prompt = _captured_prompt(settings=ProseSettings(comedy_archetype="natural"))
    assert "强者抽象剧情专项" not in default_prompt

    # read_prose_cold 的 settings 注入不经过项目文件，直接验证同一显式设置的渲染。
    seen = []
    read_prose_cold(
        _request(),
        model_call=lambda messages, **k: seen.append(messages[-1]["content"]) or {"findings": []},
        settings=ProseSettings(comedy_archetype="strong_absurd"),
    )
    prompt = seen[0]
    assert "强者抽象剧情专项" in prompt
    for term in ("目标", "逻辑", "实力", "世界反应", "推进"):
        assert term in prompt
    for term in ("无动机发癫", "为梗降智", "临时战力", "后果消失", "重复膜拜"):
        assert term in prompt
    assert "blocking" not in prompt.split("只输出一个 JSON 对象")[0]


def test_strong_absurd_project_setting_reaches_cold_read_without_touching_policy_file(tmp_path):
    from core.prose_preference_policy import save_project_overrides

    save_project_overrides(tmp_path, {"comedy_archetype": "strong_absurd"})
    prompt = _captured_prompt(project_dir=str(tmp_path))
    assert "强者抽象剧情专项" in prompt


def test_deterministic_signals_are_low_priority_hints_without_creating_findings():
    text = "他不是害怕，而是愤怒；不是退缩，而是向前。\n" * 3
    seen = []
    result = read_prose_cold(
        _request(text),
        model_call=lambda messages, **kwargs: seen.append(messages[-1]["content"]) or {"findings": []},
    )

    assert result["status"] == "no_findings"
    assert result["findings"] == []
    assert result["signal_hints"]["status"] == "ok"
    assert result["signal_hints"]["rule_version"] == "n0-signals/1.1"
    assert result["signal_hints"]["active_count"] > 0
    assert result["signal_hints"]["scope_chars"] == result["input_chars"]
    prompt = seen[0]
    assert "确定性文本线索（低优先级，不是问题结论）" in prompt
    assert "contrast_cluster" in prompt
    assert "必须由你结合上下文核实" in prompt


def test_signal_analysis_failure_does_not_block_cold_read(monkeypatch):
    from core import prose_cold_reader

    def broken(*args, **kwargs):
        raise RuntimeError("signal crash")

    monkeypatch.setattr(prose_cold_reader, "analyze_text", broken)
    result = read_prose_cold(_request(), model_call=lambda *a, **k: {"findings": []})
    assert result["status"] == "no_findings"
    assert result["signal_hints"]["status"] == "unavailable"
    assert result["signal_hints"]["error_type"] == "RuntimeError"


def test_prompt_contains_no_ai_probability_or_automatic_rewrite_instruction():
    seen = []
    read_prose_cold(_request(), model_call=lambda messages, **k: seen.append(messages) or {"findings": []})
    prompt = seen[0][-1]["content"]
    assert "AI 概率" not in prompt
    assert "直接改写" not in prompt
    assert "不得为了显示审查价值而删除自然幽默" in prompt
    assert "author_explicit" in prompt
