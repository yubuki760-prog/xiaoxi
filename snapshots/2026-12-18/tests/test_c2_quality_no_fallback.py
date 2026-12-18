"""C2 零兜底回归（RED→GREEN）：轻量级质检解析链 + 显式失败 + lore 边界归一 + 生产接线契约。

判据来源：test_output/测试点清单_50w_20261013.md P1-C2
「全程零兜底、零静默降级……兜底即失败」。
本组测试钉死四件事：
1. `_run_ai_quality_check` 对多 JSON 对象串联/缺逗号畸形输出必须多策略解析出真实分数；
2. 解析/LLM 全败时必须显式失败（passed=False、score<60），严禁 60 分假放行；
3. `LoreGapAnalyzer.analyze_and_fill` 收 dict 大纲不得在正则层炸（类型契约边界归一）；
4. ai_controller 必须把 quality_inspector 注入 chapter_generator（生产接线存在性）。
"""
import json
import re
from pathlib import Path

import pytest

from core.chapter_generator import ChapterGenerator
from core.lore_gap_analyzer import LoreGapAnalyzer

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _gen() -> ChapterGenerator:
    return ChapterGenerator(log_callback=lambda *a, **k: None)


def _check(monkeypatch, raw: str) -> dict:
    monkeypatch.setattr(
        "core.config.call_ollama_safe", lambda *a, **k: {"content": raw}, raising=True
    )
    return _gen()._run_ai_quality_check("他抬眼望向山门，云雾翻涌之间剑光如虹。" * 30, 1, {})


def test_light_check_multi_object_json_uses_first_score(monkeypatch):
    """多 JSON 对象串联：必须解析出真实分数，不得落入假放行。"""
    raw = (
        '{"score": 42, "passed": false, "issues": ["水字数"], "suggestions": []}\n'
        '{"note": "tail-object"}'
    )
    res = _check(monkeypatch, raw)
    assert res["score"] == 42, f"应解析首对象真实分数 42，实得 {res['score']}"
    assert res["passed"] is False


def test_light_check_malformed_json_field_salvage(monkeypatch):
    """缺逗号畸形 JSON：字段级挽救必须救出真实分数。"""
    res = _check(monkeypatch, '{"score": 55 "issues": ["节奏拖沓"]}')
    assert res["score"] == 55, f"字段级挽救应救出 55，实得 {res['score']}"
    assert res["passed"] is False


@pytest.mark.allow_quiet_fallback(reason="本用例专测显式失败路径：上游 generate_chapter 对质检失败吞错续跑出文，按规约须 note_quiet_fallback 留痕；断言的是显式失败而非假放行")
def test_light_check_unparseable_explicit_fail(monkeypatch):
    """完全不可解析：显式失败，严禁 60 分假放行（兜底即失败）。"""
    res = _check(monkeypatch, "这是一段完全不是 JSON 的主编评语，没有任何括号。")
    assert res["passed"] is False, "解析全败必须显式失败，不得假放行"
    assert res["score"] < 60, f"解析全败不得给及格分，实得 {res['score']}"
    assert "底线放行" not in json.dumps(res, ensure_ascii=False), "禁止底线假放行话术"
    for key in ("state_changes", "foreshadowing", "new_entities"):
        assert key in res, f"下游契约字段 {key} 不得缺失"


@pytest.mark.allow_quiet_fallback(reason="本用例专测显式失败路径：LLM 异常时上游吞错续跑出文，按规约须 note_quiet_fallback 留痕；断言的是显式失败而非伪造分数")
def test_light_check_llm_error_explicit_fail(monkeypatch):
    """LLM 调用异常：同样显式失败，不得伪造分数。"""
    def _boom(*a, **k):
        error = "LLM down"
        raise RuntimeError(error)

    monkeypatch.setattr("core.config.call_ollama_safe", _boom, raising=True)
    res = _gen()._run_ai_quality_check("正文" * 100, 1, {})
    assert res["passed"] is False, "LLM 异常必须显式失败"
    assert res["score"] < 60
    assert "底线放行" not in json.dumps(res, ensure_ascii=False)


def test_lore_gap_accepts_dict_outline(tmp_path, monkeypatch):
    """结构化 chapter_outline（dict）输入不得在正则层炸出类型错误。"""
    monkeypatch.setattr("core.config.call_ollama_safe", lambda *a, **k: {"content": ""})
    logs: list[str] = []
    analyzer = LoreGapAnalyzer(str(tmp_path), log_callback=lambda *a, **k: logs.append(str(a[0]) if a else ""))
    out = analyzer.analyze_and_fill({"title": "试炼", "setting": {"灵根": "混沌"}}, "")
    assert isinstance(out, str), "analyze_and_fill 契约返回 str"
    assert not any("expected string or bytes-like object" in m for m in logs), \
        f"dict 输入不得触类型契约错误：{logs}"


def test_ai_controller_wires_quality_inspector_into_chapter_generator():
    """生产接线契约：quality_inspector 必须注入 chapter_generator。"""
    src = (_PROJECT_ROOT / "core" / "ai_controller.py").read_text(encoding="utf-8")
    assert re.search(r"chapter_generator(?:_base)?\.quality_inspector\s*=", src), \
        "ai_controller 必须把 quality_inspector 注入 chapter_generator（缺失=段落/整章质检全跳过）"


def _state_changes():
    return {
        "character_states": {}, "world_states": {}, "new_entities": [],
        "relationship_changes": [], "plot_milestones": [],
        "health_delta": 0, "relationship_delta": 0,
    }


@pytest.mark.parametrize("response", [None, "", "not-json"])
def test_state_extraction_empty_or_bad_response_is_unevaluated(response):
    from core.quality_inspector import QualityInspector

    inspector = QualityInspector.__new__(QualityInspector)
    for name, value in (
        ("_call_model", lambda *_args, **_kwargs: response),
        ("_log", lambda *_args, **_kwargs: None),
        ("_robust_extract_json", lambda _raw: None),
    ):
        setattr(inspector, name, value)
    changes = _state_changes()

    inspector._sc_llm_extract(changes, "正文" * 300, 1)

    marker = changes["state_extraction_llm"]
    assert marker["status"] == "unevaluated"
    assert marker["reason"] == "empty_or_invalid_response"
