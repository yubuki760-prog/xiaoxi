"""跨题材污染审计不得把用户/权威计划已确认的能力与题材元素当成乱入。"""
from __future__ import annotations

from core.project_plan_builder import ProjectPlanBuilder


def test_confirmed_supernatural_perception_is_not_horror_pollution():
    builder = ProjectPlanBuilder()
    spec = {
        "genre": "近未来都市悬疑",
        "main_character": "沈砚秋",
        "main_character_pronoun": "她",
        "world_type": "旧物修复与异常感知并存；异常感知有明确边界和代价",
    }
    plan = {
        "writing_constraints": {"protagonist_name": "沈砚秋", "protagonist_pronoun": "她"},
        "power_system": {"early": "她的异常感知只在触碰旧物时出现"},
        "core_conflict": "利用超自然感知追查旧案",
    }
    issues = builder._audit_plan_pollution(plan, spec)
    assert not any("超自然" in item for item in issues), issues


def test_explicit_negative_constraint_does_not_count_as_cross_genre_pollution():
    builder = ProjectPlanBuilder()
    spec = {"genre": "近未来都市悬疑", "main_character": "沈砚秋", "main_character_pronoun": "她"}
    plan = {
        "writing_constraints": {
            "surface_settings_must_follow": [
                "所有异常现象必须有物理规则解释，禁止无逻辑的魔法式展开",
                "不得使用精灵、矮人或咒语解决案件",
            ],
            "protagonist_name": "沈砚秋", "protagonist_pronoun": "她",
        },
    }
    issues = builder._audit_plan_pollution(plan, spec)
    assert issues == [], issues


def test_positive_fantasy_intrusion_still_flagged_even_with_other_negative_rules():
    builder = ProjectPlanBuilder()
    spec = {"genre": "近未来都市悬疑", "main_character": "沈砚秋"}
    plan = {
        "writing_constraints": ["禁止无逻辑的魔法式展开"],
        "core_conflict": "精灵法师用咒语打开异世界大门",
    }
    issues = builder._audit_plan_pollution(plan, spec)
    assert any("魔法" in item for item in issues) is False  # 否定句中的魔法被忽略
    assert any("精灵" in item or "咒语" in item for item in issues)


def test_positive_clause_after_negative_constraint_is_not_exempt():
    builder = ProjectPlanBuilder()
    spec = {"genre": "都市悬疑", "main_character": "沈砚秋"}
    plan = {"writing_constraints": ["禁止滥用修仙元素，但本章要完整描写修仙斗法"]}
    issues = builder._audit_plan_pollution(plan, spec)
    assert any("修仙" in item for item in issues), issues


def test_unconfirmed_cultivation_terms_still_flagged_for_urban_story():
    builder = ProjectPlanBuilder()
    spec = {"genre": "都市悬疑", "main_character": "沈砚秋"}
    plan = {"power_system": {"early": "主角御剑飞行，元婴出窍"}}
    issues = builder._audit_plan_pollution(plan, spec)
    assert any("修仙" in item or "元婴" in item for item in issues)
