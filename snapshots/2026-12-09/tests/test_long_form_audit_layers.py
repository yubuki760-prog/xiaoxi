"""Task 7 长篇审计分层、约束输出与覆盖率契约。"""
from __future__ import annotations

import json
from pathlib import Path

from core.story_constraints import build_constraints, validate_constraints
from tools.long_form_state_audit import build_report, scan_project_state


def _runner(findings=None, checks=None):
    def run(project, *, max_llm_calls):
        base = {
            name: {"status": "executed", "checked": True, "findings": []}
            for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings")
        }
        base.update(checks or {})
        return {
            "status": "complete", "checked": True, "checks": base,
            "findings": findings or [], "llm_calls": 0, "auto_rewrite": False,
        }
    return run


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "novel"
    chapter = root / "02_章节" / "第001章"
    chapter.mkdir(parents=True)
    (chapter / "正文.md").write_text("第一章的正文，用于审计读取。", encoding="utf-8")
    return root


def test_state_and_narrative_failures_have_separate_counts(tmp_path):
    root = _project(tmp_path)
    (root / "02_章节" / "第001章" / "正文.md").write_text("  ", encoding="utf-8")
    report = build_report(root, runner=_runner(), allow_skipped=True)

    assert report["state_integrity"]["ok"] is False
    assert report["state_integrity"]["failure_counts"]["empty_body"] == 1
    assert report["narrative_audit"]["failure_count"] == 0
    assert report["failure_counts"]["state"] >= 1
    assert report["failure_counts"]["narrative"] == 0
    assert report["exit_codes"]["state"] == 1
    assert report["exit_codes"]["narrative"] == 0
    assert report["exit_code"] == 1


def test_all_skipped_is_unverified_not_audit_ok(tmp_path):
    root = _project(tmp_path)
    checks = {
        name: {"status": "skipped", "checked": False, "required": True}
        for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings")
    }
    report = build_report(root, runner=_runner(checks=checks))

    assert report["audit_ok"] is False
    assert report["narrative_audit"]["status"] == "unverified"
    assert report["narrative_audit"]["skipped_count"] == 5
    assert report["exit_codes"]["narrative"] == 1
    assert report["exit_code"] == 1


def test_constraints_are_candidate_relative_and_context_readable(tmp_path):
    root = _project(tmp_path)
    finding = {
        "chapter": 3, "severity": "warning", "issue": "伏笔超期未回收：铜钥匙",
        "suggestion": "安排回收或显式放弃", "source": "ForeshadowingPayoffManager",
        "seed_id": "seed-7",
    }
    report = build_report(
        root, runner=_runner(findings=[finding], checks={"foreshadow": {
            "status": "executed", "checked": True, "findings": [finding],
        }}),
    )
    constraints = build_constraints(report, project_id="p1")
    assert validate_constraints(constraints) == []
    assert len(constraints["constraints"]) == 1, "汇总与分项中的同一 finding 不得重复输出"
    assert constraints["constraints"][0]["type"] == "foreshadow"
    assert constraints["constraints"][0]["code"] == "foreshadow"
    assert constraints["constraints"][0]["evidence"]["seed_id"] == "seed-7"

    path = tmp_path / "constraints.json"
    path.write_text(json.dumps(constraints, ensure_ascii=False), encoding="utf-8")
    from core.quality_context_assembler import load_story_constraints
    loaded = load_story_constraints(root, constraints_path=path)
    assert loaded["schema"] == "story_constraints.v1"
    assert loaded["constraints"][0]["requires_review"] is True
    assert str(root) not in json.dumps(loaded, ensure_ascii=False)


def test_missing_body_and_duplicate_are_classified_independently(tmp_path):
    root = _project(tmp_path)
    duplicate = root / "02_章节" / "第1章"
    duplicate.mkdir()
    (duplicate / "正文.md").write_text("另一章正文", encoding="utf-8")
    (root / "02_章节" / "第002章").mkdir()

    state = scan_project_state(root)
    assert {item["reason"] for item in state["missing_or_empty_body"]} == {"missing_body"}
    assert len(state["duplicate_chapter_numbers"]) == 1
    counts = state["failure_counts"]
    assert counts["duplicate_chapter_number"] == 1
    assert counts["missing_body"] == 1


def test_overdue_foreshadow_real_ledger_positive_and_terminal_negative(tmp_path):
    from core.book_final_audit import _read_overdue_foreshadow

    state = tmp_path / "foreshadowing_state.json"

    def manager_factory(path):
        from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager
        return ForeshadowingPayoffManager(path)

    state.write_text(json.dumps({"seeds": [
        {"seed_id": "open-42", "description": "铜钥匙的来历", "chapter_planted": 1,
         "status": "planted", "expected_payoff_chapter": 2},
        {"seed_id": "paid-43", "description": "已回收的暗号", "chapter_planted": 1,
         "status": "fully_paid", "expected_payoff_chapter": 2},
    ]}, ensure_ascii=False), encoding="utf-8")

    raw, overdue = _read_overdue_foreshadow(
        state, [{"number": 4}], manager_factory,
    )
    assert raw["seeds"]
    assert [seed.seed_id for seed in overdue] == ["open-42"]
    assert overdue[0].chapter_planted == 1
    assert "铜钥匙" in overdue[0].description


def test_repetition_detects_copy_and_does_not_flag_distinct_chapters(tmp_path):
    from core.book_final_audit import _run_repetition_audit

    repeated = "他推开那扇生锈的铁门，走廊尽头的灯忽明忽暗，空气里有潮湿的铁锈味。"
    chapters = [
        {"number": 1, "content": repeated + "\n\n" + "第一章的其他情节。" * 20},
        {"number": 2, "content": repeated + "\n\n" + "第二章完全不同的发展。" * 20},
    ]
    positive = _run_repetition_audit(chapters)
    assert positive["findings"], "跨章高度相似句段必须产生 finding"
    assert positive["findings"][0]["chapters"] == [1, 2]

    distinct = [
        {"number": 1, "content": "少年在海边修补渔网，远处传来归航船只的号角。" * 10},
        {"number": 2, "content": "她在雪原上追踪狐狸，篝火映照着远处的山脊。" * 10},
    ]
    negative = _run_repetition_audit(distinct)
    assert negative["findings"] == []


def _stub_coherence_engine():
    from core.narrative_coherence_engine import (
        ChapterFingerprint,
        NarrativeCoherenceEngine,
    )

    class Engine(NarrativeCoherenceEngine):
        def __init__(self, fingerprints):
            self.fingerprints = fingerprints

        def extract_chapter_fingerprint(self, content, number, context):
            return self.fingerprints[number]

    return Engine, ChapterFingerprint


def test_timeline_reversed_time_positive_and_chronological_negative(tmp_path):
    from core.book_final_audit import _CoherenceDimensionAudit

    engine_cls, fp = _stub_coherence_engine()
    rules = type("Rules", (), {
        "allow_flashback": False, "allow_character_teleport": True,
        "missing_character_grace_chapters": 99, "allow_abrupt_emotion_change": True,
        "max_unresolved_foreshadowing": 99, "foreshadowing_overdue_chapters": 99,
    })()
    engine = engine_cls({
        1: fp(chapter_num=1, world_state={"time_of_day": "夜晚"}),
        2: fp(chapter_num=2, world_state={"time_of_day": "清晨"}),
    })
    engine.rules = rules
    audit = _CoherenceDimensionAudit([
        {"number": 1, "content": "a"}, {"number": 2, "content": "b"},
    ], engine)
    positive = audit.run("timeline")
    assert any("时间线可能倒流" in item["issue"] for item in positive["findings"])

    engine.fingerprints[2].world_state["time_of_day"] = "深夜"
    negative = audit.run("timeline")
    assert negative["findings"] == []


def test_character_teleport_positive_and_continuous_location_negative(tmp_path):
    from core.book_final_audit import _CoherenceDimensionAudit

    engine_cls, fp = _stub_coherence_engine()
    rules = type("Rules", (), {
        "allow_flashback": True, "allow_character_teleport": False,
        "missing_character_grace_chapters": 99, "allow_abrupt_emotion_change": True,
        "max_unresolved_foreshadowing": 99, "foreshadowing_overdue_chapters": 99,
    })()
    character = {"location": "上海"}
    moved = {"location": "北京"}
    engine = engine_cls({
        1: fp(chapter_num=1, character_states={"林默": character},
              character_mentions={"林默": 2}),
        2: fp(chapter_num=2, character_states={"林默": moved},
              character_mentions={"林默": 2}),
    })
    engine.rules = rules
    audit = _CoherenceDimensionAudit([
        {"number": 1, "content": "a"}, {"number": 2, "content": "b"},
    ], engine)
    positive = audit.run("characters")
    assert any("突然出现在" in item["issue"] for item in positive["findings"])

    moved["location"] = "上海"
    negative = audit.run("characters")
    assert negative["findings"] == []


def test_chapter_ending_positive_and_hooked_negative(tmp_path):
    from core.book_final_audit import _run_chapter_endings_audit

    plain = {"number": 1, "content": "第一章发生了一些事情。\n\n他收拾好东西回家休息，第二天照常上班。"}
    hooked = {"number": 2, "content": "第二章发生了一些事情。\n\n就在这时，门外忽然响起了脚步声。"}
    result = _run_chapter_endings_audit([plain, hooked])
    positions = [(item["chapter"], item.get("position")) for item in result["findings"]]
    assert (1, "章尾") in positions
    assert (2, "章尾") not in positions
