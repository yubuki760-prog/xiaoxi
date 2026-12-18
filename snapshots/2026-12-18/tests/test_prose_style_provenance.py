"""AC-13/15：默认调用边界与旧文风来源，不批量改旧项目。"""

from __future__ import annotations

import json
from pathlib import Path

from core.prose_style_policy import (
    DEFAULT_PROSE_POLICY,
    classify_style_value,
    clear_non_author_style_overrides,
    effective_style_for_prompt,
    normalize_prose_policy,
    scan_project_style_sources,
)


def test_genre_does_not_escalate_default_policy():
    inferred = normalize_prose_policy({"genre": "搞笑", "inferred_comedy": "absurd"})
    assert inferred["meme"] == "minimal"
    assert inferred["comedy"] == "natural"
    assert inferred["strong_absurd"] is False
    assert inferred["auto_cold_read"] is False
    assert inferred["auto_revision"] == "off"
    assert inferred["learning"] is False
    assert inferred["cloud_reference_consent"] is False


def test_explicit_author_request_can_escalate_only_its_own_style_scope():
    explicit = normalize_prose_policy({"author_meme_request": "more", "author_absurd_request": True})
    assert explicit["meme"] == "allowed_author_requested"
    assert explicit["strong_absurd"] is True
    assert explicit["auto_cold_read"] is False  # 文风授权不等于自动调用授权
    assert DEFAULT_PROSE_POLICY["auto_revision"] == "off"


def test_known_legacy_default_and_inferred_profile_are_distinct_from_author_style():
    known = classify_style_value("writing_style_profile", "默认平铺直叙，关键剧情采用高光微操")
    assert known["source"] == "system_default"
    assert known["removable"] is True
    inferred = classify_style_value("writing_style_profile", "冷峻克制，多用短句", {"legacy_llm_enhanced": True})
    assert inferred["source"] == "inferred"
    assert inferred["removable"] is True
    author = classify_style_value("writing_style", "冷峻克制；作者要求保留长句")
    assert author["source"] == "author_explicit_legacy_unverified"
    assert author["removable"] is False


def _legacy_style_plan(tmp_path: Path) -> Path:
    plan = {
        "writing_style": "作者手写：冷峻克制",
        "style": "自然流畅",
        "writing_style_profile": "默认平铺直叙，关键剧情采用高光微操",
        "narrative_pov": "第三人称",
    }
    path = tmp_path / "project_plan.json"
    path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return path


def test_scan_is_read_only(tmp_path: Path):
    path = _legacy_style_plan(tmp_path)
    before = path.read_bytes()
    scan = scan_project_style_sources(tmp_path)
    assert scan["project_plan"] == "project_plan.json"
    assert {item["field"] for item in scan["items"]} >= {"writing_style", "style", "writing_style_profile"}
    assert path.read_bytes() == before  # 扫描不迁移、不改旧项目


def test_clear_only_non_author_fields_and_backup_once(tmp_path: Path):
    path = _legacy_style_plan(tmp_path)
    cleared = clear_non_author_style_overrides(tmp_path)
    assert cleared["ok"] is True
    assert cleared["cleared_fields"] == ["writing_style_profile"]
    after = json.loads(path.read_text(encoding="utf-8"))
    assert after["writing_style"] == "作者手写：冷峻克制"
    assert after["style"] == "自然流畅"
    assert "writing_style_profile" not in after
    backup = tmp_path / "system" / "backups" / "style_provenance" / "project_plan.before_clear.json"
    assert backup.exists()
    again = clear_non_author_style_overrides(tmp_path)
    assert again["changed"] is False
    assert len(list((tmp_path / "system" / "backups" / "style_provenance").glob("*.json"))) == 1


def test_repeated_clear_creates_backup_of_each_pre_clear_state(tmp_path: Path):
    path = tmp_path / "project_plan.json"
    first = {
        "writing_style_profile": "默认平铺直叙，关键剧情采用高光微操",
        "style": "自然流畅",
        "_style_sources": {"style": {"source": "system_default"}},
    }
    path.write_text(json.dumps(first, ensure_ascii=False), encoding="utf-8")

    assert clear_non_author_style_overrides(tmp_path)["changed"] is True
    second = json.loads(path.read_text(encoding="utf-8"))
    assert "writing_style_profile" not in second
    second["writing_style"] = "默认平铺直叙"
    second["_style_sources"]["writing_style"] = {"source": "system_default"}
    path.write_text(json.dumps(second, ensure_ascii=False), encoding="utf-8")
    second_before = path.read_bytes()

    result = clear_non_author_style_overrides(tmp_path)
    assert result["changed"] is True
    assert result["cleared_fields"] == ["writing_style"]
    second_backup = Path(result["backup"])
    assert second_backup.exists()
    assert second_backup.name != "project_plan.before_clear.json"
    assert second_backup.read_bytes() == second_before
    assert json.loads(second_backup.read_text(encoding="utf-8"))["writing_style"] == "默认平铺直叙"


def test_clear_refuses_ambiguous_source_without_explicit_confirmation(tmp_path: Path):
    path = tmp_path / "project_plan.json"
    path.write_text(json.dumps({"writing_style_profile": "可能是作者手改的未知风格"}), encoding="utf-8")
    result = clear_non_author_style_overrides(tmp_path)
    assert result["ok"] is False
    assert result["reason"] == "author_confirmation_required"
    assert path.exists()


def test_metadata_system_default_is_removable(tmp_path: Path):
    path = tmp_path / "project_plan.json"
    path.write_text(json.dumps({
        "writing_style_profile": "系统旧默认：高光微操",
        "_style_sources": {"writing_style_profile": {"source": "system_default"}},
    }), encoding="utf-8")
    result = clear_non_author_style_overrides(tmp_path)
    assert result["ok"] is True
    assert result["cleared_fields"] == ["writing_style_profile"]


def test_clear_unknown_requires_and_accepts_explicit_author_confirmation(tmp_path: Path):
    path = tmp_path / "project_plan.json"
    path.write_text(json.dumps({"writing_style_profile": "来源不明但作者确认不要再用的画像"}), encoding="utf-8")
    assert clear_non_author_style_overrides(tmp_path)["ok"] is False
    confirmed = clear_non_author_style_overrides(tmp_path, confirm_unknown=True)
    assert confirmed["ok"] is True
    assert confirmed["changed"] is True
    assert confirmed["cleared_fields"] == ["writing_style_profile"]
    assert "writing_style_profile" not in json.loads(path.read_text(encoding="utf-8"))


def test_effective_style_deduplicates_identical_legacy_fields():
    view = effective_style_for_prompt({
        "style": "自然流畅",
        "writing_style": "自然流畅",
        "writing_style_profile": "",
    })
    assert view["style"] == "自然流畅"
    assert view["style_parts"] == ["自然流畅"]


def test_effective_style_does_not_drop_author_text_or_duplicate_profile():
    plan = {
        "writing_style": "自然流畅",
        "style": "自然流畅",
        "writing_style_profile": "默认平铺直叙，关键剧情采用高光微操",
    }
    view = effective_style_for_prompt(plan)
    assert view["style"] == "自然流畅"
    assert view["profile"] == ""
    assert view["suppressed_fields"] == ["writing_style_profile"]
    explicit = dict(plan, _style_sources={"writing_style_profile": {"source": "author_explicit"}})
    assert effective_style_for_prompt(explicit)["profile"] == plan["writing_style_profile"]
