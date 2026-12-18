"""AC-4：六件套/镜像/多候选复制故障与 dirty 快照恢复证据。"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from core.chapter_persistence_subscriber import (
    ChapterPersistenceSubscriber,
    replay_dirty_compensations,
)


class _PPM:
    def __init__(self):
        self.commits = []
        self.dirty = []
        self.errors = []
        self.state = {"current_chapter": 0}
        self.saves = 0

    def commit_chapter_files(self, files):
        self.commits.append(files)
        return True

    def mark_state_dirty(self, value):
        self.dirty.append(value)

    def append_error_log(self, **kwargs):
        self.errors.append(kwargs)

    def append_generation_log(self, *args, **kwargs):
        return None

    def load_project_state(self):
        return dict(self.state)

    def save_project_state(self, state):
        self.saves += 1
        self.state.update(state)


def _make_subscriber(tmp_path):
    sub = ChapterPersistenceSubscriber.__new__(ChapterPersistenceSubscriber)
    sub.project_path = str(tmp_path)
    sub.layout = SimpleNamespace(**{
        name: (lambda n, name=name: tmp_path / f"{name}_{n}")
        for name in (
            "chapter_text_path", "chapter_recap_path", "chapter_annotation_path",
            "chapter_quality_md_path", "chapter_json_path", "chapter_quality_json_path",
        )
    })
    sub.ppm = _PPM()
    sub._load_prev_recap = lambda n: None
    sub._sync_manuscript = lambda *args: None
    sub._refresh_notes = lambda *args: None
    return sub


def _event(**overrides):
    data = {
        "chapter_num": 1, "content": "旧生成稿", "content_summary": "摘要",
        "title": "第一章", "quality": {"passed": True, "score": 80},
    }
    data.update(overrides)
    return data


def test_sixpiece_failure_marks_replayable_dirty_and_does_not_advance(tmp_path):
    sub = _make_subscriber(tmp_path)
    sub.ppm.commit_chapter_files = lambda files: False

    assert sub.on_chapter_generated(**_event(event_id="evt-dirty")) is False
    assert sub.ppm.saves == 0
    payload = sub.ppm.dirty[-1]["payload"]
    assert sub.ppm.dirty[-1]["op"] == "rewrite_chapter_files"
    assert payload["chapter_num"] == 1
    assert payload["reason"] == "commit_chapter_files failed"
    assert payload["replayable"] is True
    assert payload["event"]["content"] == "旧生成稿"
    assert sub.ppm.errors[-1]["error_type"] == "CommitFailed"


def test_manuscript_mirror_failure_is_audited_without_rolling_back_sixpiece(
    tmp_path, monkeypatch,
):
    import core.chapter_persistence_subscriber as module

    sub = _make_subscriber(tmp_path)
    sub.layout.manuscript_chapter_path = lambda chapter: str(
        tmp_path / "04_正文" / f"第{chapter:03d}章.md"
    )
    sub._sync_manuscript = ChapterPersistenceSubscriber._sync_manuscript.__get__(sub)

    def fail_replace(_src, _dst):
        raise OSError("locked by antivirus")

    monkeypatch.setattr(module.os, "replace", fail_replace)
    assert sub.on_chapter_generated(**_event(event_id="evt-mirror")) is True
    assert len(sub.ppm.commits) == 1
    assert sub.ppm.saves == 1
    assert sub.ppm.errors[-1]["error_type"] == "ManuscriptSyncFailed"
    assert "04_正文" in sub.ppm.errors[-1]["error_message"]
    assert not Path(sub.layout.manuscript_chapter_path(1)).exists()


def test_multi_candidate_copy_failure_is_structured_but_primary_save_succeeds(
    tmp_path, monkeypatch,
):
    import shutil

    from core.chapter_persistence_mixin import ChapterPersistenceMixin

    source = tmp_path / "generated" / "第001章.md"
    source.parent.mkdir(parents=True)
    source.write_text("权威生成稿", encoding="utf-8")
    good = tmp_path / "good"
    bad = tmp_path / "bad"
    host = SimpleNamespace()
    monkeypatch.setattr(
        ChapterPersistenceMixin, "_log", lambda self, *args, **kwargs: None, raising=False,
    )
    original_copy = shutil.copy2

    def fail_copy(src, dst):
        if str(bad) in str(dst):
            raise OSError("candidate directory locked")
        return original_copy(src, dst)

    monkeypatch.setattr("core.chapter_persistence_mixin.shutil.copy2", fail_copy)
    result = ChapterPersistenceMixin._copy_chapter_to_target_dirs(
        host, str(source), 1, [str(good), str(bad)], {"filepath": str(source), "success": True},
    )

    assert result["success"] is True
    assert result["copy_failures"][0]["project_dir"] == str(bad)
    assert "candidate directory locked" in result["copy_failures"][0]["error"]
    assert result["degraded"] is True
    copied = good / "02_章节" / "第001章" / "正文.md"
    assert copied.read_text(encoding="utf-8") == "权威生成稿"


def test_failed_sixpiece_event_snapshot_replays_and_clears_dirty(tmp_path, monkeypatch):
    sub = ChapterPersistenceSubscriber(str(tmp_path))
    original = sub.ppm.commit_chapter_files
    calls = {"n": 0}

    def fail_once(files):
        calls["n"] += 1
        return False if calls["n"] == 1 else original(files)

    monkeypatch.setattr(sub.ppm, "commit_chapter_files", fail_once)
    assert sub.on_chapter_generated(**_event(event_id="evt-replay", content="可恢复正文")) is False
    dirty_path = tmp_path / "system" / "state_dirty.json"
    assert dirty_path.is_file()

    assert replay_dirty_compensations(tmp_path) is True
    assert not dirty_path.exists()
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    assert body.read_text(encoding="utf-8") == "可恢复正文"


def test_ppm_commit_failure_files_payload_replays_without_original_event(
    tmp_path, monkeypatch,
):
    from core.project_persistence_manager import get_persistence_manager

    ppm = get_persistence_manager(str(tmp_path))
    target = tmp_path / "02_章节" / "第001章" / "章节数据.json"
    original_replace = ppm._ccf_replace_one

    def fail_once(*args, **kwargs):
        if not getattr(ppm, "_failed_once", False):
            ppm._failed_once = True
            raise OSError("replace locked")
        return original_replace(*args, **kwargs)

    monkeypatch.setattr(ppm, "_ccf_replace_one", fail_once)
    assert ppm.commit_chapter_files([(target, {"chapter": 1})]) is False
    dirty = json.loads((tmp_path / "system" / "state_dirty.json").read_text(encoding="utf-8"))
    operation = dirty["ops"][-1]
    assert operation["op"] == "retry_commit_chapter_files"
    assert operation["payload"]["files"][0]["path"] == str(target)

    assert replay_dirty_compensations(tmp_path) is True
    assert target.is_file()
    assert not (tmp_path / "system" / "state_dirty.json").exists()


def test_legacy_dirty_without_snapshot_is_retained_not_dropped(tmp_path):
    from core.project_persistence_manager import get_persistence_manager

    ppm = get_persistence_manager(str(tmp_path))
    ppm.mark_state_dirty({"op": "rewrite_chapter_files", "payload": {"chapter_num": 1}})

    assert replay_dirty_compensations(tmp_path) is False
    assert (tmp_path / "system" / "state_dirty.json").is_file()
