"""Task6：订阅者不得用迟到事件覆盖用户修改；重复事件不重复推进非幂等效果。"""

from __future__ import annotations

from types import SimpleNamespace

from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber


class PPM:
    def __init__(self):
        self.commits = []
        self.dirty = []
        self.errors = []
        self.logs = []
        self.state = {"current_chapter": 0}
        self.saves = 0

    def commit_chapter_files(self, files):
        self.commits.append(files)
        return True

    def mark_state_dirty(self, value):
        self.dirty.append(value)

    def append_error_log(self, **kwargs):
        self.errors.append(kwargs)

    def append_generation_log(self, phase, action, details=None, duration_secs=None):
        self.logs.append({"phase": phase, "action": action, "details": details or {}})

    def load_project_state(self):
        return dict(self.state)

    def save_project_state(self, state):
        self.saves += 1
        self.state.update(state)


def make_subscriber(tmp_path, state_guard=None):
    sub = ChapterPersistenceSubscriber.__new__(ChapterPersistenceSubscriber)
    sub.project_path = str(tmp_path)
    sub.layout = SimpleNamespace(**{
        name: (lambda n, name=name: tmp_path / f"{name}_{n}")
        for name in (
            "chapter_text_path", "chapter_recap_path", "chapter_annotation_path",
            "chapter_quality_md_path", "chapter_json_path", "chapter_quality_json_path",
        )
    })
    sub.ppm = PPM()
    sub._load_prev_recap = lambda n: None
    sub._sync_manuscript = lambda *args: None
    sub._refresh_notes = lambda *args: None
    sub._state_guard = state_guard
    return sub


def event(**overrides):
    data = {
        "chapter_num": 1, "content": "旧生成稿", "content_summary": "摘要",
        "title": "第一章", "quality": {"passed": True, "score": 80},
    }
    data.update(overrides)
    return data


def test_locally_modified_state_blocks_late_generated_event(tmp_path):
    guard = SimpleNamespace(preflight_event=lambda chapter, content, **kwargs: "locally_modified")
    sub = make_subscriber(tmp_path, guard)
    assert sub.on_chapter_generated(**event()) is True
    assert sub.ppm.commits == []
    assert sub.ppm.logs == []


def test_corrupt_state_blocks_overwrite_and_marks_dirty(tmp_path):
    guard = SimpleNamespace(preflight_event=lambda chapter, content, **kwargs: "state_unavailable")
    sub = make_subscriber(tmp_path, guard)
    assert sub.on_chapter_generated(**event()) is False
    assert sub.ppm.commits == []
    assert sub.ppm.dirty


def test_failed_quality_event_never_writes_formal_projection(tmp_path):
    sub = make_subscriber(tmp_path, SimpleNamespace(preflight_event=lambda *a, **k: "proceed"))
    assert sub.on_chapter_generated(**event(quality={"passed": False, "quality_status": "blocked"})) is True
    committed = sub.ppm.commits[0]
    assert {path for path, _ in committed} == {
        sub.layout.chapter_quality_md_path(1),
        sub.layout.chapter_quality_json_path(1),
    }
    assert sub.ppm.saves == 0
    assert sub.ppm.logs == [{
        "phase": "chapter_generation",
        "action": "rejected_quality_audit_only",
        "details": {"chapter_num": 1, "quality_status": "blocked", "files": 2},
    }]


def test_repeated_event_skips_duplicate_project_state_advance(tmp_path):
    class Guard:
        def __init__(self):
            self.events = set()
            self.consumed = set()

        def preflight_event(self, chapter, content, *, event_id=""):
            if event_id in self.consumed:
                return "duplicate_event"
            self.events.add(event_id)
            return "proceed"

        def mark_event_processed(self, chapter, event_id):
            self.consumed.add(event_id)

    sub = make_subscriber(tmp_path, Guard())
    assert sub.on_chapter_generated(**event(event_id="task:1:accepted")) is True
    assert sub.on_chapter_generated(**event(event_id="task:1:accepted")) is True
    assert len(sub.ppm.commits) == 1  # 同 event 的 consumed 回执阻止重复提交
    assert sub.on_chapter_generated(**event(event_id="task:1:accepted:new")) is True
    assert len(sub.ppm.commits) == 2  # 不同 event 的同稿恢复可幂等覆盖
    assert sub.ppm.saves == 1  # 非幂等项目状态不因同章重放重复推进
