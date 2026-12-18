"""P364: 大纲加载、状态迁移与 outline_id 文件边界安全。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.unified_outline_pipeline import UnifiedOutlinePipeline


@pytest.fixture
def pipe(tmp_path):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(tmp_path / "proj")) is True
    assert pipeline.create_outline(outline_id="o1", title="书", total_chapters=10)
    return pipeline


def _write_raw(pipe, oid, data):
    path = Path(pipe.data_dir) / "outlines" / f"{oid}.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_corrupt_outline_rows_are_quarantined_not_partially_loaded(tmp_path):
    root = tmp_path / "proj"
    outlines = root / ".outline_pipeline" / "outlines"
    outlines.mkdir(parents=True)
    (outlines / "good.json").write_text(json.dumps({"outline_id": "good", "state": "draft", "version": 1}), encoding="utf-8")
    (outlines / "list.json").write_text("[]", encoding="utf-8")
    (outlines / "badjson.json").write_text("{", encoding="utf-8")
    (outlines / "badversion.json").write_text(json.dumps({"outline_id": "badversion", "state": "draft", "version": None}), encoding="utf-8")
    (outlines / "badstate.json").write_text(json.dumps({"outline_id": "badstate", "state": None, "version": 2}), encoding="utf-8")

    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(root)) is True
    assert pipeline.get_state("good") == "draft"
    assert pipeline.get_state("badstate") == "draft"
    assert "list" not in pipeline._outlines
    assert "badjson" not in pipeline._outlines
    assert pipeline.get_outline("badversion")["version"] == 1  # ty: ignore[not-subscriptable]


def test_transition_rejects_unknown_target_instead_of_silent_draft(pipe):
    before = pipe.get_outline("o1")
    assert pipe.transition_state("o1", "not-a-state") is None
    assert pipe.get_outline("o1")["state"] == before["state"]
    assert pipe.can_transition_to("o1", "not-a-state") is False
    assert pipe.transition_state("o1", None) is None


def test_transition_repairs_non_integer_version_before_increment(pipe):
    data = pipe._outlines["o1"]
    data["version"] = None
    updated = pipe.transition_state("o1", "generating")
    assert updated is not None
    assert updated["version"] == 2


def test_confirm_repairs_bad_version_and_unknown_current_state(pipe):
    data = pipe._outlines["o1"]
    data["state"] = "unknown"
    data["version"] = "bad"
    assert pipe.confirm_outline("o1") is False
    assert data["state"] == "draft"
    assert data["version"] == 1


@pytest.mark.parametrize("oid", ["../escape", "a/b", "a\\b", "..", "", ".", "a\x00b"])
def test_unsafe_outline_ids_rejected_at_creation(tmp_path, oid):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(tmp_path / "proj")) is True
    created = pipeline.create_outline(outline_id=oid, title="书")
    if oid in {"", "."}:
        # 空 ID 由系统生成；"." 不是安全文件名，也必须拒绝。
        assert (created is not None) if oid == "" else created is None
    else:
        assert created is None
    assert not (tmp_path / "escape.json").exists()
    assert not (tmp_path / "proj" / ".outline_pipeline" / "outlines" / "a").exists()


def test_unsafe_loaded_outline_id_cannot_escape_data_dir(pipe):
    assert pipe._get_outline_path("../outside") is None
    assert pipe._get_version_dir("../outside") is None
    assert pipe.get_state("../outside") is None
    assert pipe.transition_state("../outside", "generating") is None


def test_initialize_non_string_project_dir_returns_false(tmp_path):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(None) is False
    assert pipeline.initialize(7) is False
    assert not pipeline.is_initialized
