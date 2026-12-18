"""project_plan.json 结构损坏时，揭露边界必须显式 unavailable 而非抛错。"""
import json

import pytest


@pytest.mark.parametrize("payload", [[], None, "plan", 42])
def test_non_object_project_plan_is_unavailable(tmp_path, payload):
    from core.lore_revelation_evidence import load_project_plan_context

    (tmp_path / "project_plan.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )

    result = load_project_plan_context(tmp_path)

    assert result["status"] == "unavailable"
    assert result["reveal_boundaries"] == []
    assert result["authorized_abilities"] == []


def test_power_system_is_preserved_as_stage_context_without_chapter_map(tmp_path):
    from core.lore_plan_context import load_project_plan_context
    from core.quality_lore_prompt import build_lore_prompt

    payload = {
        "chapter_count": 8,
        "power_system": {
            "early": "只能察觉篡改痕迹",
            "mid": "出现幻听与记忆负荷",
            "late": "彻底理解显影液以记忆换真相的本质",
        },
    }
    (tmp_path / "project_plan.json").write_text(json.dumps(payload), encoding="utf-8")
    plan = load_project_plan_context(tmp_path)
    assert "late: 彻底理解显影液以记忆换真相的本质" in plan["power_system_context"]
    assert plan["stage_chapter_map"] == {}
    prompt = build_lore_prompt("正文", 3, {
        "chapters": [{"chapter_num": 3, "summary": "调查员上门"}],
        "project_plan_context": plan,
    })
    assert "彻底理解显影液以记忆换真相的本质" in prompt
    assert "不得仅凭 early/mid/late 标签推断具体章节" in prompt


def test_non_object_project_config_does_not_abort_valid_plan(tmp_path):
    from core.lore_revelation_evidence import load_project_plan_context

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "reveal_nodes": ["第二章揭示边界"],
    }), encoding="utf-8")
    system = tmp_path / "system"
    system.mkdir()
    (system / "project_config.json").write_text("[]", encoding="utf-8")

    result = load_project_plan_context(tmp_path)

    assert result["status"] == "available"
    assert result["reveal_boundaries"] == ["第二章揭示边界"]
