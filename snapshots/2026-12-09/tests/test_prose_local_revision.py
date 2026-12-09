"""N5：局部精修的 span、事实保护、坏映射、报告与幂等候选。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.prose_local_revision import (
    RevisionConflictError,
    apply_revision_plan,
    build_revision_prompt,
    create_revision_candidate,
    prepare_revision,
    select_safe_spans,
)


def test_number_person_term_item_and_foreshadow_loss_blocks_safe():
    text = "林远把三张工牌交给王队，旧工牌仍能打开西门；他答应明天归还钥匙，失踪的记录员仍是谜团。"
    start, end = 0, len(text)
    plan = {"replacements": [{"start": start, "end": end, "replacement": "林远把工牌交了，事情结束。"}]}
    result = apply_revision_plan(text, plan, protected_facts=["三张工牌", "王队", "西门", "归还钥匙", "记录员"])
    assert result["safe"] is False
    assert result["changed"] is True
    codes = {item["code"] for item in result["violations"]}
    assert {"number_missing", "entity_missing", "protected_fact_missing"} <= codes
    assert result["candidate_text"] != text
    assert result["spans"][0]["status"] == "blocked"


def test_same_facts_style_change_is_safe_and_exact_span_diff():
    text = "他非常非常愤怒，怒火像潮水一样淹没了他。林远攥着三张工牌，站在西门。"
    start = text.index("他非常")
    end = text.index("林远")
    replacement = "他攥紧拳头，没有说话。"
    result = apply_revision_plan(
        text,
        {"replacements": [{"start": start, "end": end, "replacement": replacement}]},
        protected_facts=["三张工牌", "西门"],
    )
    assert result["safe"] is True
    assert result["candidate_text"] == text[:start] + replacement + text[end:]
    assert result["spans"][0]["original"] == text[start:end]
    assert result["spans"][0]["replacement"] == replacement
    assert result["violations"] == []


@pytest.mark.parametrize("plan", [
    {"replacements": [{"start": 0, "end": 999, "replacement": "越界"}]},
    {"replacements": [{"start": 4, "end": 2, "replacement": "反向"}]},
    {"replacements": [{"start": 0, "end": 4, "replacement": "第一段"}, {"start": 2, "end": 8, "replacement": "重叠"}]},
    {"replacements": [{"start": 0, "end": 4, "replacement": "缺少定位", "original": "不匹配原文"}]},
    {"whole_chapter": "直接输出整章"},
])
def test_bad_spans_and_whole_chapter_are_rejected(plan):
    text = "第一段原文。第二段原文。"
    with pytest.raises(ValueError):
        apply_revision_plan(text, plan)


def test_missing_segment_and_extra_explanation_rejected_by_prepare():
    text = "第一段原文。第二段原文。"
    prompt = build_revision_prompt(text, [{"start": 0, "end": 6}], protected_facts=[])
    assert "start" in prompt and "禁止输出整章" in prompt
    with pytest.raises(ValueError):
        prepare_revision(text, {"replacements": []}, requested_spans=[{"start": 0, "end": 6}])
    with pytest.raises(ValueError):
        prepare_revision(text, {"explanation": "我改好了", "replacements": "不是列表"}, requested_spans=[])


def test_partial_adoption_only_replaces_selected_safe_span():
    text = "他很愤怒。林远有三张工牌。她坐在窗边。"
    second = text.index("林远")
    third = text.index("她坐")
    spans = [(0, second, "他攥紧拳头。"), (second, third, "林远丢掉工牌。"), (third, len(text), "她望着雨。")]
    plan = {"replacements": [
        {"start": start, "end": end, "replacement": replacement}
        for start, end, replacement in spans
    ]}
    result = apply_revision_plan(text, plan, protected_facts=["三张工牌"])
    assert result["spans"][1]["status"] == "blocked"
    selected = select_safe_spans(result, [0], base_text=text)
    assert selected["candidate_text"].startswith("他攥紧拳头。")
    assert "林远有三张工牌" in selected["candidate_text"]
    with pytest.raises(ValueError):
        select_safe_spans(result, [1], base_text=text)
    with pytest.raises(RevisionConflictError):
        select_safe_spans(result, [0], base_text="用户手改后的正文")


def test_report_persists_hashes_and_idempotent_candidate(tmp_path: Path):
    from core.chapter_state_store import ChapterStateStore

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="run-1", fencing_token="token-1", lease_seconds=600)
    plan = {"replacements": [{"start": 0, "end": len(text), "replacement": "林远手里有三张工牌。"}]}
    first = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, plan=plan,
        protected_facts=["三张工牌"], run_id="run-1", fencing_token="token-1",
        expected_version=running.version, idempotency_key="rev-1", prompt_version="local-v1",
    )
    assert first["safe"] is True
    assert first["candidate_hash"]
    report_path = Path(first["report_path"])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["base_hash"] and report["candidate_hash"]
    assert report["prompt_version"] == "local-v1"
    assert report["idempotency_key"] == "rev-1"
    assert report["spans"]

    second = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, plan=plan,
        protected_facts=["三张工牌"], run_id="run-1", fencing_token="token-1",
        expected_version=1, idempotency_key="rev-1", prompt_version="local-v1",
    )
    assert second["idempotent_replay"] is True
    assert second["candidate_hash"] == first["candidate_hash"]
    assert second["state_version"] == first["state_version"]


def test_adopt_safe_revision_and_revert_previous_accepted_idempotently(tmp_path: Path):
    from core.chapter_state_store import ChapterStateStore

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="run-1", fencing_token="token-1", lease_seconds=600)
    original_candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run-1", fencing_token="token-1", content=text,
    )
    original_accepted = store.commit_candidate(
        1, expected_version=original_candidate.version, run_id="run-1", fencing_token="token-1",
        content_hash=original_candidate.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=original_accepted.accepted_hash)
    running = store.start_run(
        1, expected_version=store.load(1).version, run_id="run-1", fencing_token="token-1", lease_seconds=600,
    )
    plan = {"replacements": [{"start": 0, "end": len(text), "replacement": "林远手里有三张工牌。"}]}
    candidate = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, plan=plan, protected_facts=["三张工牌"],
        run_id="run-1", fencing_token="token-1", expected_version=running.version, idempotency_key="rev-adopt",
    )
    accepted = __import__("core.prose_local_revision", fromlist=["adopt_revision_candidate"]).adopt_revision_candidate(
        tmp_path, chapter_num=1, report=candidate, expected_version=candidate["state_version"],
        run_id="run-1", fencing_token="token-1", event_id="rev-adopt:event", effect={"summary_revision": True},
    )
    assert accepted["accepted_hash"] == candidate["candidate_hash"]
    assert accepted["derived_projection_status"] in {"pending", "stale"}
    state_after_adopt = store.load(1)
    assert state_after_adopt.quality_status == "needs_review"
    assert state_after_adopt.score is None
    assert state_after_adopt.effects["rev-adopt:event"]["effect"]["literary_quality_reevaluated"] is False
    replay = __import__("core.prose_local_revision", fromlist=["adopt_revision_candidate"]).adopt_revision_candidate(
        tmp_path, chapter_num=1, report=candidate, expected_version=candidate["state_version"],
        run_id="run-1", fencing_token="token-1", event_id="rev-adopt:event", effect={"summary_revision": True},
    )
    assert replay["idempotent_replay"] is True

    reverted = __import__("core.prose_local_revision", fromlist=["revert_last_accepted_revision"]).revert_last_accepted_revision(
        tmp_path, chapter_num=1, expected_version=accepted["version"], run_id="run-1", fencing_token="token-1",
    )
    assert reverted["accepted_hash"] != candidate["candidate_hash"]
    assert store.authoritative_content(1) == text
    state_after_revert = store.load(1)
    assert state_after_revert.quality_status == "needs_review"
    assert state_after_revert.score is None


def test_quality_reevaluation_rejects_stale_hash(tmp_path: Path):
    from core.chapter_state_store import ChapterStateStore, QualityHashConflictError

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "正文")
    with pytest.raises(QualityHashConflictError):
        store.record_quality_for_hash(
            1, content_hash="stale-hash", quality_status="passed", score=90,
        )
    assert store.load(1).version == legacy.version


def test_blocked_revision_cannot_be_adopted(tmp_path: Path):
    from core.chapter_state_store import ChapterStateStore

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="run-1", fencing_token="token-1", lease_seconds=600)
    plan = {"replacements": [{"start": 0, "end": len(text), "replacement": "事情结束了。"}]}
    candidate = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, plan=plan, protected_facts=["三张工牌"],
        run_id="run-1", fencing_token="token-1", expected_version=running.version, idempotency_key="rev-blocked",
    )
    assert candidate["safe"] is False
    with pytest.raises(ValueError):
        __import__("core.prose_local_revision", fromlist=["adopt_revision_candidate"]).adopt_revision_candidate(
            tmp_path, chapter_num=1, report=candidate, expected_version=candidate["state_version"],
            run_id="run-1", fencing_token="token-1",
        )


def test_light_and_texture_modes_change_prompt_but_not_fact_gate():
    text = "他很愤怒。林远有三张工牌。"
    spans = [{"start": 0, "end": 5}]
    light = build_revision_prompt(text, spans, protected_facts=["三张工牌"], mode="light")
    texture = build_revision_prompt(text, spans, protected_facts=["三张工牌"], mode="texture")
    assert "只删除重复解释和明显赘语" in light
    assert "允许调整节奏、视角距离和动作/对话呈现" in texture
    assert "不得改变人名、数字" in light and "不得改变人名、数字" in texture
    with pytest.raises(ValueError):
        build_revision_prompt(text, spans, protected_facts=[], mode="whole_chapter")


def test_execute_revision_uses_model_json_and_rejects_whole_chapter():
    from core.prose_local_revision import execute_revision

    text = "他非常愤怒。林远有三张工牌。"
    requested = [{"start": 0, "end": 6}]
    calls = []

    def model_call(messages, **kwargs):
        calls.append((messages, kwargs))
        return {"content": json.dumps({"replacements": [
            {"start": 0, "end": 6, "original": text[:6], "replacement": "他攥紧拳头。"},
        ]}, ensure_ascii=False)}

    result = execute_revision(
        text, requested_spans=requested, protected_facts=["三张工牌"],
        model_call=model_call, mode="light",
    )
    assert result["safe"] is True and result["mode"] == "light"
    assert len(calls) == 1 and calls[0][1]["timeout"] > 0
    assert "light" in calls[0][0][0]["content"]

    with pytest.raises(ValueError):
        execute_revision(
            text, requested_spans=requested, protected_facts=[],
            model_call=lambda *_a, **_k: {"content": json.dumps({"text": "整章替换"})},
        )


def test_revision_service_prepare_adopt_reopen_and_revert(tmp_path: Path):
    from core.prose_local_revision import RevisionService, adopt_revision_candidate
    from core.chapter_state_store import ChapterStateStore

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup", fencing_token="setup-token", lease_seconds=600,
    )
    original = store.write_candidate(
        1, expected_version=running.version, run_id="setup", fencing_token="setup-token", content=text,
    )
    first = store.commit_candidate(
        1, expected_version=original.version, run_id="setup", fencing_token="setup-token",
        content_hash=original.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=first.accepted_hash)

    service = RevisionService(
        tmp_path, chapter_num=1,
        quality_evaluator=lambda _content, _chapter: {"score": 80, "passed": True, "quality_status": "passed"},
    )
    plan = {"replacements": [{"start": 0, "end": len(text), "replacement": "林远手里有三张工牌。"}]}
    report = service.prepare(plan=plan, protected_facts=["三张工牌"], idempotency_key="service-1")
    assert report["safe"] is True and report["state_version"] > 0
    reopened = RevisionService(
        tmp_path, chapter_num=1,
        quality_evaluator=lambda _content, _chapter: {"score": 80, "passed": True, "quality_status": "passed"},
    )
    adopted = reopened.adopt(report)
    assert adopted["accepted_hash"] == report["candidate_hash"]
    assert reopened.store.authoritative_content(1) == "林远手里有三张工牌。"
    replay = reopened.adopt(report)
    assert replay["idempotent_replay"] is True
    reverted = reopened.revert()
    assert reverted["accepted_hash"] == first.accepted_hash

    with pytest.raises(ValueError):
        adopt_revision_candidate(
            tmp_path, chapter_num=1, report={**report, "safe": False}, expected_version=1,
            run_id="x", fencing_token="x",
        )


def test_revision_service_refuses_active_other_writers_lease(tmp_path: Path):
    from core.prose_local_revision import RevisionService
    from core.chapter_state_store import ChapterStateStore, LeaseHeldError

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "正文")
    store.start_run(
        1, expected_version=legacy.version, run_id="active-writer",
        fencing_token="writer-token", lease_seconds=600,
    )
    service = RevisionService(tmp_path, chapter_num=1)
    with pytest.raises(LeaseHeldError):
        service.prepare(
            plan={"replacements": [{"start": 0, "end": 2, "replacement": "新文"}]},
            protected_facts=[], idempotency_key="busy-1",
        )
    assert store.load(1).run_id == "active-writer"


def test_user_external_edit_conflict_requires_new_diff(tmp_path: Path):
    from core.chapter_state_store import ChapterStateStore

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="run-1", fencing_token="token-1", lease_seconds=600)
    plan = {"replacements": [{"start": 0, "end": len(text), "replacement": "林远手里有三张工牌。"}]}
    first = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, plan=plan,
        protected_facts=["三张工牌"], run_id="run-1", fencing_token="token-1",
        expected_version=running.version, idempotency_key="rev-2",
    )
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text("用户已经手改了正文。", encoding="utf-8")
    with pytest.raises(RevisionConflictError):
        create_revision_candidate(
            tmp_path, chapter_num=1, base_text=text, plan=plan,
            protected_facts=["三张工牌"], run_id="run-1", fencing_token="token-1",
            expected_version=first["state_version"], idempotency_key="rev-3",
        )
