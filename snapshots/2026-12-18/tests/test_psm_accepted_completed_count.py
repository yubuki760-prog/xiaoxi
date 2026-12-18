"""启动恢复的 completed_chapters 必须来自 accepted state，而非候选或旧 0。"""
from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin


class _Host(AIProjectStateSyncMixin):
    def __init__(self):
        self.calls = []
        self.project_state = SimpleNamespace(
            get_state=lambda: SimpleNamespace(total_chapters=0, total_volumes=0),
            set_progress=lambda **kwargs: self.calls.append(kwargs),
        )

    def _log(self, *_args, **_kwargs):
        pass


def test_two_accepted_and_missing_rest_count_as_two(tmp_path):
    for chapter in (1, 2):
        _accepted_project_chapter(tmp_path, chapter)
    host = _Host()
    task = {"project_dir": str(tmp_path), "total_chapters": 8, "total_volumes": 1}
    host._psm_apply_recovered_progress(task)
    progress = host.calls[-1]
    assert progress["completed_chapters"] == 2
    assert progress["total_chapters"] == 8


def test_recovery_sets_current_chapter_after_accepted(tmp_path):
    _accepted_project_chapter(tmp_path, 1)
    host = _Host()
    task = {"project_dir": str(tmp_path), "total_chapters": 8, "total_volumes": 1}
    host._psm_apply_recovered_progress(task)
    progress = host.calls[-1]
    assert progress["current_chapter"] == 2


def test_unknown_total_counts_from_store_and_does_not_skip(tmp_path):
    for chapter in (1, 2, 3):
        _accepted_project_chapter(tmp_path, chapter)
    host = _Host()
    task = {"project_dir": str(tmp_path)}
    host._psm_apply_recovered_progress(task)
    progress = host.calls[-1]
    assert progress["total_chapters"] == 3
    assert progress["completed_chapters"] == 3
    assert progress["current_chapter"] == 3


def _accepted_project_chapter(root, chapter):
    from core.chapter_state_store import ChapterStateStore

    text = f"第{chapter}章已接受的正文内容。" * 10
    store = ChapterStateStore(root)
    legacy = store.initialize_legacy(chapter, text)
    running = store.start_run(
        chapter, expected_version=legacy.version, run_id=f"r{chapter}",
        fencing_token=f"f{chapter}", lease_seconds=600,
    )
    candidate = store.write_candidate(
        chapter, expected_version=running.version, run_id=f"r{chapter}",
        fencing_token=f"f{chapter}", content=text,
    )
    store.commit_candidate(
        chapter, expected_version=candidate.version, run_id=f"r{chapter}",
        fencing_token=f"f{chapter}", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
