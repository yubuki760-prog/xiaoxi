"""真实运行器不得用旧正文/缺失回执冒充 accepted 成功。"""
from __future__ import annotations

import json

from core.chapter_acceptance_receipt import body_sha256, inspect_chapter_receipt


def _project(tmp_path, *, source="accepted_ai", quality="passed", accepted=True, artifacts=True):
    root = tmp_path / "第001章"
    (root / "system").mkdir(parents=True)
    text = "她修好旧收音机并听见门外的脚步声。" * 4
    (root / "正文.md").write_text(text, encoding="utf-8")
    digest = body_sha256(text)
    (root / "system" / "state.json").write_text(json.dumps({
        "source_status": source, "quality_status": quality,
        "accepted_hash": digest if accepted else "", "version": 7,
    }), encoding="utf-8")
    if artifacts:
        (root / "chapter_001.json").write_text("{}", encoding="utf-8")
        (root / "前情叙述.txt").write_text("前情", encoding="utf-8")
        (root / "批注笔记.md").write_text("批注", encoding="utf-8")
    return root, digest


def test_current_accepted_hash_and_artifacts_pass(tmp_path):
    root, digest = _project(tmp_path)
    receipt = inspect_chapter_receipt(root, 1)
    assert receipt["status"] == "accepted_current"
    assert receipt["accepted"] is True
    assert receipt["body_sha256"] == digest
    assert receipt["missing_artifacts"] == []


def test_old_body_without_state_is_legacy_unverified_not_completed(tmp_path):
    root, _ = _project(tmp_path)
    (root / "system" / "state.json").unlink()
    receipt = inspect_chapter_receipt(root, 1)
    assert receipt["status"] == "legacy_unverified"
    assert receipt["accepted"] is False


def test_rejected_or_candidate_body_is_not_generated_success(tmp_path):
    root, _ = _project(tmp_path, source="candidate", quality="needs_review")
    receipt = inspect_chapter_receipt(root, 1)
    assert receipt["status"] == "not_accepted"
    assert receipt["accepted"] is False


def test_disk_body_changed_after_acceptance_is_hash_mismatch(tmp_path):
    root, _ = _project(tmp_path)
    (root / "正文.md").write_text("外部修改后的另一段正文。" * 8, encoding="utf-8")
    receipt = inspect_chapter_receipt(root, 1)
    assert receipt["status"] == "accepted_hash_mismatch"
    assert receipt["accepted"] is False


def test_missing_artifacts_are_visible_even_when_body_hash_matches(tmp_path):
    root, _ = _project(tmp_path, artifacts=False)
    receipt = inspect_chapter_receipt(root, 1)
    assert receipt["status"] == "projection_incomplete"
    assert receipt["accepted"] is True
    assert set(receipt["missing_artifacts"]) == {"chapter_001.json", "前情叙述.txt", "批注笔记.md"}


def test_pending_facts_and_foreshadow_block_full_completion_but_keep_accepted(tmp_path):
    root, _ = _project(tmp_path)
    state_path = root / "system" / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["derived_invalidations"] = [
        {"target": "summary", "status": "current"},
        {"target": "facts", "status": "pending"},
        {"target": "foreshadow", "status": "pending"},
        {"target": "audit", "status": "pending"},
    ]
    state_path.write_text(json.dumps(state), encoding="utf-8")

    receipt = inspect_chapter_receipt(root, 1)

    assert receipt["status"] == "derived_projections_pending"
    assert receipt["accepted"] is True
    assert receipt["pending_targets"] == ["facts", "foreshadow"]


def test_missing_body_is_not_success(tmp_path):
    root = tmp_path / "第001章"
    root.mkdir()
    assert inspect_chapter_receipt(root, 1)["status"] == "missing_body"
