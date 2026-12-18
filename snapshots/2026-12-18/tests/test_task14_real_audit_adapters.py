"""Task14 真实全书审计适配：确定性、显式覆盖、异常可见与规模验证。"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from core import book_final_audit
from core.book_final_audit import CHECK_NAMES, save_audit_reports


def _write_legacy_chapters(project: Path, count: int) -> None:
    for number in range(1, count + 1):
        path = project / "02_章节" / f"第{number:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"第{number}章\n\n"
            "林川走进城门，忽然听见远处传来钟声。"
            "他决定先寻找线索，再决定下一步。\n",
            encoding="utf-8",
        )


@pytest.mark.parametrize("count", [30, 47])
def test_real_project_five_checks_have_truthful_coverage(tmp_path: Path, count: int) -> None:
    _write_legacy_chapters(tmp_path, count)

    result = book_final_audit.run_project_audit(tmp_path)

    assert result.checked is True
    assert set(CHECK_NAMES).issubset(result.checks)
    assert result.llm_calls == 0
    assert result.checks["timeline"]["status"] == "executed"
    assert result.checks["characters"]["status"] == "executed"
    assert result.checks["repetition"]["status"] == "executed"
    assert result.checks["chapter_endings"]["status"] == "executed"
    # 正文伏笔启发式已执行；项目台账不存在，必须同时声明台账未核验。
    assert result.checks["foreshadow"]["status"] == "executed"
    assert result.checks["foreshadow"]["ledger_checked"] is False
    assert "ledger_reason" in result.checks["foreshadow"]
    assert result.checks["timeline"]["chapters_checked"] == count
    assert result.checks["characters"]["chapters_checked"] == count
    assert result.checks["repetition"]["chapters_checked"] == count
    assert result.checks["chapter_endings"]["chapters_checked"] == count
    assert result.checks["repetition"]["coverage_complete"] is False
    assert "语义桥段" in result.checks["repetition"]["reason"]
    assert result.checks["chapter_endings"]["coverage_complete"] is False
    assert "启发式" in result.checks["chapter_endings"]["reason"]
    assert result.status == "partial"


def test_run_full_audit_defaults_to_real_project_handlers_but_explicit_empty_still_skips(tmp_path: Path) -> None:
    _write_legacy_chapters(tmp_path, 2)

    result = book_final_audit.run_full_audit(tmp_path)
    assert result.checks["timeline"]["status"] == "executed"
    assert result.checks["repetition"]["status"] == "executed"

    explicit = book_final_audit.run_full_audit(tmp_path, handlers={}, executed=set())
    assert all(explicit.checks[name]["status"] == "skipped" for name in CHECK_NAMES)


def test_coherence_exception_marks_three_checks_failed_and_reports_error(tmp_path: Path) -> None:
    chapters = [{"number": 1, "content": "第一章正文。"}, {"number": 2, "content": "第二章正文。"}]

    class BrokenCoherence:
        def extract_chapter_fingerprint(self, content, number, context=None):
            message = "coherence exploded"
            raise RuntimeError(message)

    handlers = book_final_audit.build_default_handlers(
        tmp_path, chapters=chapters, coherence_engine=BrokenCoherence(),
    )
    result = book_final_audit.run_project_audit(tmp_path, handlers=handlers)

    assert result.status == "partial"
    assert result.checked is False
    for name in ("timeline", "characters", "foreshadow"):
        assert result.checks[name]["status"] == "failed"
        assert result.checks[name]["checked"] is False
        assert "coherence exploded" in result.checks[name]["error"]
    assert result.checks["repetition"]["status"] == "executed"
    assert result.checks["chapter_endings"]["status"] == "executed"


def test_repetition_and_endings_report_real_chapter_locations(tmp_path: Path) -> None:
    repeated = (
        "黑衣人与少年在竹林中交战，刀剑碰撞声惊动了飞鸟。"
        "这是一段用于跨章相似检测的完整情节，包含相同的事件与动作。"
    )
    chapters = [
        {"number": 3, "content": "第3章\n\n" + repeated + "\n\n他猛然转身，门外响起脚步声。"},
        {"number": 8, "content": "第8章\n\n" + repeated + "\n\n一切终于结束。"},
    ]

    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)

    repetition = result.checks["repetition"]
    assert repetition["status"] == "executed"
    assert repetition["findings"], "应报告跨章重复候选"
    finding = repetition["findings"][0]
    assert finding["chapters"] == [3, 8]
    assert finding["similarity"] >= 0.85
    assert finding["suggestion"]

    endings = result.checks["chapter_endings"]
    assert endings["status"] == "executed"
    assert endings["opening_checked"] == 2
    assert endings["ending_checked"] == 2
    assert any(item.get("chapter") == 8 for item in endings["findings"])
    assert all(item.get("suggestion") for item in endings["findings"])


def test_foreshadow_manager_overdue_is_adapted_and_corrupt_ledger_is_unverified(tmp_path: Path) -> None:
    state_path = tmp_path / "system" / "foreshadowing_state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    seed = {
        "seed_id": "seed-1",
        "description": "师父的可疑身份",
        "chapter_planted": 1,
        "status": "planted",
        "urgency": "normal",
    }
    state_path.write_text(json.dumps({"seeds": [seed]}, ensure_ascii=False), encoding="utf-8")

    result = book_final_audit.run_project_audit(
        tmp_path,
        chapters=[{"number": 25, "content": "第二十五章正文，师父仍未说明身份。"}],
    )

    foreshadow = result.checks["foreshadow"]
    assert foreshadow["status"] == "executed"
    assert foreshadow["ledger_checked"] is True
    assert foreshadow["overdue_count"] == 1
    assert any(item.get("seed_id") == "seed-1" for item in foreshadow["findings"])

    state_path.write_text("{not-json", encoding="utf-8")
    corrupt = book_final_audit.run_project_audit(
        tmp_path,
        chapters=[{"number": 25, "content": "第二十五章正文。"}],
    )
    assert corrupt.checks["foreshadow"]["ledger_checked"] is False
    assert corrupt.checks["foreshadow"]["status"] == "unverified"
    assert "JSON" in corrupt.checks["foreshadow"]["ledger_reason"]
    assert corrupt.checked is False


def test_chapter_loading_failure_is_visible_and_not_silently_skipped(tmp_path: Path) -> None:
    _write_legacy_chapters(tmp_path, 2)

    def failing_loader(project_dir):
        return [{"number": 1, "content": "正文"}], [{"chapter": 2, "error": "候选文件缺失"}]

    result = book_final_audit.run_project_audit(tmp_path, chapter_loader=failing_loader)

    assert result.checked is False
    assert result.status == "partial"
    assert result.checks["chapters"]["checked"] is False
    assert result.checks["chapters"]["failed"] == [{"chapter": 2, "error": "候选文件缺失"}]
    for name in CHECK_NAMES:
        assert name in result.checks


def test_timeline_and_character_scope_are_explicit_for_legacy_project(tmp_path: Path) -> None:
    chapters = [{"number": 1, "content": "林川走进城门。"}, {"number": 2, "content": "林川回到房间。"}]

    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    for name in ("timeline", "characters"):
        assert result.checks[name]["mode"] == "deterministic_text_heuristic"
        assert result.checks[name]["persistent_state_checked"] is False
        assert "persistent_state_reason" in result.checks[name]

    timeline_path = tmp_path / "system" / "timeline.json"
    character_path = tmp_path / "system" / "character_states.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text("{broken", encoding="utf-8")
    character_path.write_text("{broken", encoding="utf-8")
    corrupt = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    assert corrupt.checked is False
    assert corrupt.checks["timeline"]["persistent_state_checked"] is False
    assert corrupt.checks["timeline"]["status"] == "unverified"
    assert corrupt.checks["characters"]["persistent_state_checked"] is False
    assert corrupt.checks["characters"]["status"] == "unverified"
    assert "JSON" in corrupt.checks["timeline"]["persistent_state_reason"]
    assert "JSON" in corrupt.checks["characters"]["persistent_state_reason"]


def test_empty_or_initial_state_ledgers_are_not_claimed_as_checked(tmp_path: Path) -> None:
    chapters = [{"number": 1, "content": "林川走进城门。"}]
    system = tmp_path / "system"
    system.mkdir(parents=True)
    (system / "timeline.json").write_text(json.dumps({"events": []}), encoding="utf-8")
    (system / "character_states.json").write_text(json.dumps({
        "characters": {"林川": {"status": "alive", "chapter_last_seen": 0}},
    }), encoding="utf-8")

    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)

    timeline = result.checks["timeline"]
    characters = result.checks["characters"]
    assert timeline["persistent_state_checked"] is False
    assert timeline["timeline_event_count"] == 0
    assert timeline["coverage_complete"] is False
    assert characters["persistent_state_checked"] is False
    assert characters["character_state_evidence_count"] == 0
    assert characters["coverage_complete"] is False
    assert "尚未逐章核对日期" in timeline["persistent_state_reason"]
    assert "生死" in characters["persistent_state_reason"]

    state_path = system / "character_states.json"
    state_path.write_text(json.dumps({
        "characters": {"林川": {"chapter_last_seen": "未知"}},
    }), encoding="utf-8")
    malformed = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    assert malformed.checks["characters"]["character_state_evidence_count"] == 0


def test_populated_state_ledger_is_read_but_not_full_fact_adjudication(tmp_path: Path) -> None:
    chapters = [{"number": 2, "content": "林川走进城门。"}]
    system = tmp_path / "system"
    system.mkdir(parents=True)
    (system / "timeline.json").write_text(json.dumps({
        "events": [{"event_id": "e1", "chapter": 2, "event": "入城"}],
    }), encoding="utf-8")
    (system / "character_states.json").write_text(json.dumps({
        "characters": {"林川": {"status": "alive", "chapter_last_seen": 2}},
    }), encoding="utf-8")

    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)

    timeline = result.checks["timeline"]
    characters = result.checks["characters"]
    assert timeline["timeline_event_count"] == 1
    assert timeline["persistent_state_checked"] is True
    assert timeline["coverage_complete"] is False
    assert characters["character_state_evidence_count"] == 1
    assert characters["persistent_state_checked"] is True
    assert characters["coverage_complete"] is False
    assert "尚未逐章核对" in timeline["persistent_state_reason"]
    assert "尚未逐章核对" in characters["persistent_state_reason"]


def test_saved_markdown_contains_scope_limitations_and_actionable_locations(tmp_path: Path) -> None:
    chapters = [{"number": 8, "content": "林川走进城门。\n\n他猛然转身，门外响起脚步声。"}]
    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    paths = save_audit_reports(tmp_path, result)
    markdown = Path(paths["md"]).read_text(encoding="utf-8")
    data = json.loads(Path(paths["json"]).read_text(encoding="utf-8"))

    assert "persistent_state_reason" in markdown
    assert "ledger_reason" in markdown
    assert "第 8 章" in markdown or "8" in markdown
    assert "建议：" in markdown
    assert data["checks"]["timeline"]["persistent_state_checked"] is False
    assert data["auto_rewrite"] is False


def test_character_ledger_asset_violations_are_reported_per_chapter(tmp_path: Path) -> None:
    ledger_path = tmp_path / "system" / "setting_ledger.json"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps({
        "setting_cards": [{
            "name": "林川",
            "card_type": "character",
            "character_assets": {"lifecycle": [{
                "asset": "青锋剑", "status": "destroyed", "chapter": 2,
            }]},
        }],
    }, ensure_ascii=False), encoding="utf-8")
    chapters = [
        {"number": 2, "content": "林川放下已经断裂的青锋剑。"},
        {"number": 3, "content": "林川再次拔出青锋剑迎敌。"},
    ]

    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    characters = result.checks["characters"]

    assert characters["status"] == "executed"
    assert characters["character_ledger_checked"] is True
    assert characters["character_asset_ledger_checked"] is True
    assert characters["persistent_state_checked"] is False
    assert characters["ledger_violation_count"] >= 1
    assert any(item.get("chapter") == 3 and "青锋剑" in item["issue"]
               for item in characters["findings"])


def test_corrupt_character_ledger_is_checked_false(tmp_path: Path) -> None:
    ledger_path = tmp_path / "system" / "setting_ledger.json"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text("{broken", encoding="utf-8")

    result = book_final_audit.run_project_audit(
        tmp_path, chapters=[{"number": 1, "content": "林川走进城门。"}],
    )

    assert result.checked is False
    assert result.checks["characters"]["status"] == "unverified"
    assert result.checks["characters"]["character_ledger_checked"] is False
    assert "setting_ledger" in result.checks["characters"]["persistent_state_reason"]


def test_repetition_sampling_covers_chapter_endings(tmp_path: Path) -> None:
    filler = "\n\n".join(
        f"第{index}段叙述包含独立行动与环境细节，用于把目标重复情节推到采样窗口之外。"
        for index in range(12)
    )
    repeated = "黑衣人与少年在竹林中交战，刀剑碰撞声惊动了飞鸟，随后两人同时后退。"
    chapters = [
        {"number": 2, "content": filler + "\n\n" + repeated},
        {"number": 9, "content": filler + "\n\n" + repeated},
    ]

    sampled = book_final_audit._audit_sentences(chapters[0]["content"])
    assert any("黑衣人" in sentence for sentence in sampled)
    result = book_final_audit.run_project_audit(tmp_path, chapters=chapters)
    assert result.checks["repetition"]["status"] == "executed"


def test_character_ledger_accepts_legacy_prefixed_assets(tmp_path: Path) -> None:
    ledger_path = tmp_path / "system" / "setting_ledger.json"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps({
        "setting_cards": [{
            "name": "林川",
            "ledger_character_assets": {"lifecycle": [{
                "asset": "青锋剑", "status": "destroyed", "chapter": 1,
            }]},
        }],
    }, ensure_ascii=False), encoding="utf-8")

    result = book_final_audit.run_project_audit(
        tmp_path, chapters=[{"number": 2, "content": "林川握着青锋剑走来。"}],
    )
    assert result.checks["characters"]["ledger_violation_count"] == 1


def test_large_legacy_book_completes_without_quadratic_sentence_explosion(tmp_path: Path) -> None:
    _write_legacy_chapters(tmp_path, 47)
    started = time.monotonic()
    result = book_final_audit.run_project_audit(tmp_path)
    elapsed = time.monotonic() - started

    assert result.checks["repetition"]["status"] == "executed"
    assert elapsed < 30.0, f"真实47章审计耗时异常：{elapsed:.2f}s"
