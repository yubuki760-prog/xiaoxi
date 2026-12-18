"""WP-DATA：统一质检上下文的项目隔离、来源清单与缺失语义。"""
from __future__ import annotations

import json

from core.quality_context_assembler import assemble_quality_context


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _project_with_cards(tmp_path):
    outline = {"chapters": [{"chapter_num": 1, "summary": "开场"}]}
    _write_json(tmp_path / "01_大纲" / "machine_outline.json", outline)
    _write_json(tmp_path / "03_设定" / "设定卡片" / "character" / "001_a.json", {
        "name": "虚构修表匠", "card_type": "character", "summary": "谨慎的修表匠",
    })
    _write_json(tmp_path / "03_设定" / "设定卡片" / "worldview" / "002_w.json", {
        "name": "虚构城市", "card_type": "worldview", "summary": "潮汐驱动的城市",
    })
    _write_json(tmp_path / "system" / "foreshadow_tracker.json", {
        "foreshadows": [{"id": "f-1", "description": "未解释的刻痕", "status": "planted"}],
    })
    return outline


def test_project_cards_fill_missing_top_level_outline_blocks(tmp_path):
    _project_with_cards(tmp_path)

    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)

    assert context is not None
    assert len(context["chapters"]) == 1
    assert context["characters"][0]["name"] == "虚构修表匠"
    assert context["world_setting"]["cards"][0]["name"] == "虚构城市"
    assert context["foreshadowing"][0]["id"] == "f-1"
    manifest = context["source_manifest"]
    assert manifest["context_revision"]
    assert {item["block"] for item in manifest["sources"]} >= {
        "chapters", "characters", "world_setting", "foreshadowing",
    }
    assert context["availability"]["characters"] == "available"
    assert context["availability"]["world_setting"] == "available"
    assert context["availability"]["foreshadowing"] == "available"


def test_empty_project_distinguishes_not_applicable_from_unavailable(tmp_path):
    _write_json(tmp_path / "01_大纲" / "machine_outline.json", {
        "chapters": [{"chapter_num": 1}],
    })

    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)

    assert context["availability"]["characters"] == "not_applicable"
    assert context["availability"]["world_setting"] == "not_applicable"
    assert context["availability"]["foreshadowing"] == "not_applicable"
    assert context["character_growth_trajectory"] == {}
    assert context["availability"]["character_growth_trajectory"] == "not_applicable"


def test_corrupt_card_or_state_is_unavailable_not_empty_story_violation(tmp_path):
    _write_json(tmp_path / "01_大纲" / "machine_outline.json", {
        "chapters": [{"chapter_num": 1}],
    })
    bad_card = tmp_path / "03_设定" / "角色卡" / "broken.json"
    bad_card.parent.mkdir(parents=True)
    bad_card.write_text("{", encoding="utf-8")
    _write_json(tmp_path / "system" / "foreshadow_tracker.json", {
        "foreshadows": [{"id": "f-1"}],
    })

    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)

    assert context["availability"]["characters"] == "unavailable"
    assert context["block_reasons"]["characters"]
    assert context["availability"]["foreshadowing"] == "available"


def test_existing_outline_is_enriched_without_disk_or_project(tmp_path):
    outline = {"chapters": [{"chapter_num": 2}], "characters": [{"name": "已有角色"}]}
    context = assemble_quality_context(outline, {}, chapter_num=2)
    assert context["characters"] == outline["characters"]
    assert context["source_manifest"]["context_revision"]
    assert context["source_manifest"]["project_id"] == ""


def test_no_outline_and_no_project_still_returns_none():
    assert assemble_quality_context(None, {}, chapter_num=1) is None


def test_project_isolation_and_same_input_revision_stable(tmp_path):
    other = tmp_path / "other"
    _project_with_cards(tmp_path)
    _write_json(other / "01_大纲" / "machine_outline.json", {"chapters": [{"chapter_num": 1}]})
    _write_json(other / "03_设定" / "角色卡" / "b.json", {
        "name": "另一本书角色", "card_type": "character",
    })

    first = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)
    second = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)
    foreign = assemble_quality_context({}, {"project_dir": str(other)}, chapter_num=1)

    assert first["source_manifest"]["context_revision"] == second["source_manifest"]["context_revision"]
    assert foreign["characters"][0]["name"] == "另一本书角色"
    assert all("虚构修表匠" not in json.dumps(foreign, ensure_ascii=False) for _ in [0])


def test_projection_status_comes_from_accepted_hash_without_calling_llm(tmp_path):
    from core.chapter_state_store import ChapterStateStore

    _write_json(tmp_path / "01_大纲" / "machine_outline.json", {"chapters": [{"chapter_num": 1}]})
    store = ChapterStateStore(tmp_path)
    store.initialize_legacy(1, "旧正文")

    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)
    projections = context["projection_status"]

    assert projections["summary"]["status"] == "current"
    assert projections["summary"]["usable_as_current"] is False, "legacy 无 accepted_hash 不得冒充当前 accepted 投影"
    assert projections["summary"]["chapter"] == 1


def test_rewrite_continuity_s2_is_plan_not_happened_fact(tmp_path):
    from core.chapter_continuity_context import continuity_guide

    chapter_dir = tmp_path / "02_章节" / "第001章"
    _write_json(chapter_dir / "次级产出_章纲.json", {
        "outline": {"immutable_facts": ["她尚未离开车站"]},
    })

    guide = continuity_guide({"project_dir": str(tmp_path)}, 2)

    assert "S2 仅为待执行方案，不是已发生事实" in guide
    assert "她尚未离开车站" in guide


def test_rewrite_continuity_rejects_failed_s1_and_keeps_degradation_warning(tmp_path):
    from core.chapter_continuity_context import continuity_guide

    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    (chapter_dir / "次级产出_正文.md").write_text("次级正文", encoding="utf-8")
    _write_json(chapter_dir / "次级产出_质检.json", {"valid": False})
    plan = {
        "project_dir": str(tmp_path),
        "_book_run_degradation": {"consecutive_s1": 2},
    }

    guide = continuity_guide(plan, 2)

    assert "S1 未通过连续性确认" in guide
    assert "前两章连续使用 S1 次级正文" in guide
    assert continuity_guide(plan, 1).count("S1") == 1
