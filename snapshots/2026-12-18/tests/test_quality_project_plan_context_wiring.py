"""真实质检入口必须携带 project_plan 的授权与揭露边界。"""
from __future__ import annotations

import json

from core.quality_context_assembler import assemble_quality_context


def test_assemble_context_loads_plan_boundaries_and_abilities(tmp_path):
    (tmp_path / "01_大纲").mkdir()
    (tmp_path / "01_大纲" / "full_hierarchical_outline.json").write_text(
        json.dumps({"chapters": [{"chapter_num": 1, "summary": "第一章"}]}),
        encoding="utf-8",
    )
    (tmp_path / "project_plan.json").write_text(json.dumps({
        "power_system": {"early": "触觉共情读取残留记忆，代价是幻觉"},
        "writing_constraints": {"semantic_setting_rules": {
            "deep_settings_reveal_boundary": ["算法机制与阈值不得在第一章完全揭露"],
        }},
    }), encoding="utf-8")
    outline = assemble_quality_context(
        None, {"project_dir": str(tmp_path)}, chapter_num=1,
    )
    assert outline is not None
    assert outline["lore_revelation_boundaries"] == ["算法机制与阈值不得在第一章完全揭露"]
    context = outline["project_plan_context"]
    assert context["status"] == "available"
    assert any("触觉共情" in item for item in context["authorized_abilities"])
