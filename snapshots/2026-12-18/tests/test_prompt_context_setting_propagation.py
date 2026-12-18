"""最终写作 prompt 必须消费已构建的世界规则、角色档案与前情。"""
from __future__ import annotations

from core.chapter_prompt_context_mixin import ChapterPromptContextMixin


class _Host(ChapterPromptContextMixin):
    def _bcp_opening_iron_rules(self, *args):
        pass

    def _bcp_project_guidance(self, *args):
        pass


def _render(context, chapter=1):
    parts = []
    _Host()._bcp_world_constraints(context, "悬疑", "克制", 2500, parts)
    return "\n".join(parts)


def test_first_chapter_keeps_world_rules_and_character_cards():
    context = {
        "world_setting": (
            "【全局设定索引】算法熵增税：读取被抹除记忆会扣除信用点。\n"
            "【登场角色深度档案】沈砚秋：旧物修复师，能力有精神侵蚀代价。"
        ),
        "world_data": {},
    }
    prompt = _render(context)
    assert "算法熵增税" in prompt
    assert "沈砚秋" in prompt
    assert "精神侵蚀代价" in prompt


def test_previous_context_reaches_later_chapter_prompt():
    context = {
        "world_setting": "世界规则",
        "previous_context": "上一章她取得义肢中的记忆线索。",
        "last_chapter_ending": "由独立上章结尾入口渲染，本方法不重复注入。",
        "world_data": {},
    }
    prompt = _render(context, chapter=2)
    assert "上一章她取得义肢中的记忆线索" in prompt
    assert prompt.count("由独立上章结尾入口渲染") == 0


def test_existing_world_data_notes_are_not_duplicated():
    context = {
        "world_setting": "算法熵增税",
        "world_data": {"constraints": {"world_setting_notes": "额外约束"}},
    }
    prompt = _render(context)
    assert prompt.count("额外约束") == 1
    assert prompt.count("算法熵增税") == 1


def test_setting_render_dedupes_and_prioritizes_character_cards():
    from core.prompt_setting_budget import render_setting_context

    text = (
        "【全局规则】算法熵增税。\n\n【全局规则】算法熵增税。\n\n"
        "【登场角色深度档案】沈砚秋：能力有代价。"
    )
    rendered = render_setting_context(text)
    assert rendered.count("算法熵增税") == 1
    assert "登场角色深度档案" in rendered
    assert "沈砚秋" in rendered


def test_setting_budget_marks_omission_instead_of_claiming_full_context():
    from core.prompt_setting_budget import render_setting_context

    blocks = [f"规则{i}：" + "很长的设定内容" * 100 for i in range(20)]
    rendered = render_setting_context("\n\n".join(blocks), max_chars=1200)
    assert len(rendered) < 1800
    assert "设定预算说明" in rendered
    assert "未注入" in rendered


def test_zero_checked_setting_cards_is_unevaluated_not_zero_coverage():
    from core.quality_inspector import QualityInspector

    enhanced = {}
    QualityInspector._apply_setting_violations(
        type("H", (), {"_setting_violation_penalty": lambda *args: None})(), enhanced, {"violations": [], "coverage_score": 0.0, "checked_cards": 0},
    )
    assert "setting_coverage" not in enhanced


def test_unbound_chapter_setting_coverage_is_advisory_not_hard_gap():
    from core.quality_inspector import QualityInspector

    enhanced = {}
    QualityInspector._apply_setting_violations(
        type("H", (), {"_setting_violation_penalty": lambda *args: None})(),
        enhanced,
        {"violations": [], "coverage_score": 0.0, "checked_cards": 2,
         "coverage_scope": "unbound_all_retrieved_cards"},
    )
    assert "setting_coverage" not in enhanced
    assert enhanced["setting_coverage_advisory"]["scope"] == "unbound_all_retrieved_cards"


def test_chapter_bound_coverage_excludes_unbound_cards_from_denominator():
    from core.setting_constraint_enforcer import get_setting_constraint_enforcer

    cards = [
        {"name": "录音", "source": "creative_engine", "chapter_num": 2,
         "detail": "本章必须出现，录音里有关键证据"},
        {"name": "全书远期系统", "source": "creative_engine", "detail": "远期才出现"},
        {"name": "用户钦定题材", "source": "core_details", "detail": "悬疑"},
    ]
    report = get_setting_constraint_enforcer().check_violations_batch("她检查录音。", cards, 2)
    assert report["checked_cards"] == 1
    assert report["covered_cards"] == 1
    assert report["coverage_score"] == 1.0
    assert report["coverage_scope"] == "chapter_bound_cards"


def test_checked_low_setting_coverage_still_reports_real_gap():
    from core.quality_inspector import QualityInspector

    enhanced = {}
    QualityInspector._apply_setting_violations(
        type("H", (), {"_setting_violation_penalty": lambda *args: None})(), enhanced, {"violations": [], "coverage_score": 0.0, "checked_cards": 8},
    )
    assert enhanced["setting_coverage"]["score"] == 60
    assert "0%" in enhanced["setting_coverage"]["issue"]

