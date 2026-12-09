"""AC-6：TaskExecutor 主循环与 helper 的六类质量输入终态一致。"""

from __future__ import annotations

import pytest

from core.ai_controller_helpers import AIControllerHelperMixin
from core.chapter_application_service import ChapterApplicationService
from core.task_executor import TaskExecutor


class _Generator:
    def __init__(self):
        self.calls = []

    def generate_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "content": "正文", "summary": "摘要"}


class _Inspector:
    def __init__(self, inspection):
        self.inspection = inspection or {"passed": True, "score": 88, "issues": []}

    def inspect_chapter(self, **kwargs):
        return dict(self.inspection)


class _Tracker:
    def __init__(self):
        self.calls = []

    def update_progress(self, **kwargs):
        self.calls.append(kwargs)
        return True


class _Errors:
    def __init__(self):
        self.calls = []

    def record_error(self, **kwargs):
        self.calls.append(kwargs)
        return "error-1"


class _Subscriber:
    def __init__(self):
        self.calls = []

    def on_chapter_generated(self, **kwargs):
        self.calls.append(kwargs)
        return True


class _Bus:
    def __init__(self):
        self.events = []

    def publish(self, name, **payload):
        self.events.append((name, payload))


def _host(tmp_path, *, inspection=None):
    from types import SimpleNamespace

    generator = _Generator()
    tracker = _Tracker()
    errors = _Errors()
    subscriber = _Subscriber()
    bus = _Bus()
    host = SimpleNamespace(
        chapter_generator=generator,
        quality_inspector=_Inspector(inspection),
        progress_tracker=tracker,
        error_handler=errors,
        event_bus=bus,
        _log=lambda *args, **kwargs: None,
    )
    plan = {"task_id": "task-1", "project_dir": str(tmp_path), "total_chapters": 1}
    service = ChapterApplicationService(host, plan, subscriber=subscriber)
    return SimpleNamespace(
        service=service, host=host, plan=plan, generator=generator,
        tracker=tracker, errors=errors, subscriber=subscriber, bus=bus,
    )


CASES = [
    ("basic", {"passed": False, "score": 55, "issues": ["基础检查失败"]}, False,
     "retried", "needs_review", "quality_not_accepted"),
    ("ai", {"passed": False, "score": 40, "issues": ["AI 质检失败"]}, False,
     "retried", "needs_review", "quality_not_accepted"),
    ("critic", {}, True, "retried", "needs_review", "quality_not_accepted"),
    ("l0", {"passed": True, "score": 99, "l0_violations": ["l0_continuity_hard_error"]}, False,
     "blocked", "failed", "l0_unresolved"),
    ("exempt", {"passed": False, "score": 90, "exemption_tag": "反套路豁免"}, False,
     "exempt", "exempt", ""),
]


def _executor(env):
    executor = TaskExecutor.__new__(TaskExecutor)
    for name in (
        "chapter_generator", "quality_inspector", "progress_tracker",
        "error_handler", "event_bus",
    ):
        setattr(executor, name, getattr(env.host, name))
    executor._log = lambda *args, **kwargs: None
    executor._ensure_quality_rules = lambda plan: None
    executor._extract_and_update_lore = lambda *args: None
    executor._executor_commit_chapter = None
    return executor


def _run_entry(env, entry, monkeypatch, *, budget=0):
    import core.ai_controller_helpers as helpers

    monkeypatch.setattr(helpers, "opening_rewrite_budget", lambda *args: budget)
    commits = []

    def commit(project_dir, task_plan, chapter, content, decision=None, **kwargs):
        commits.append({"content": content, "decision": decision, **kwargs})
        return {
            "accepted": bool(decision.passed), "content_hash": f"hash-{len(commits)}",
            "state_version": 1,
        }

    monkeypatch.setattr(
        ChapterApplicationService, "_subscriber_for", lambda self, project_dir: env.subscriber,
    )
    original_init = ChapterApplicationService.__init__

    def init(self, controller, task_plan, **kwargs):
        original_init(self, controller, task_plan, **kwargs)
        self.commit = commit

    monkeypatch.setattr(ChapterApplicationService, "__init__", init)
    if entry == "helper":
        raw = AIControllerHelperMixin._gcb_generate_and_inspect(
            env.host, "task-1", 1, env.plan,
        )
        row = raw["result"]
    else:
        executor = _executor(env)
        outcome = executor._generate_chapters_batch(env.plan, 1, 1)
        row = outcome["results"][-1]
    return row, commits


@pytest.mark.parametrize("entry", ["executor", "helper"])
@pytest.mark.parametrize("case", CASES, ids=lambda item: item[0])
def test_six_quality_inputs_match_across_entries(tmp_path, monkeypatch, entry, case):
    name, inspection, critic, expected_disposition, expected_status, expected_error = case
    env = _host(tmp_path, inspection=inspection)
    if critic:
        env.host.quality_inspector = None
        env.generator.generate_chapter = lambda **kwargs: {
            "success": True, "content": "正文", "summary": "摘要",
            "critic_result": {"passed": False, "score": 35, "is_valid": False},
        }

    row, commits = _run_entry(env, entry, monkeypatch)

    assert len(commits) == 1
    decision = commits[0]["decision"]
    assert decision.disposition.value == expected_disposition
    assert decision.quality_status == expected_status
    assert row["quality_status"] == expected_status
    assert row["quality_passed"] is (expected_status in {"passed", "tolerated", "exempt"})
    assert row.get("error_type", "") == expected_error
    assert commits[0]["content"] == "正文"
    progress = env.tracker.calls[-1]
    assert progress["quality_status"] == expected_status
    assert progress["success"] is row["quality_passed"]
    if expected_status == "exempt":
        generated, completed = [payload for name, payload in env.bus.events]
        assert generated["quality_status"] == "exempt"
        assert generated["disposition"] == "exempt"
        assert completed["quality_status"] == "exempt"


@pytest.mark.parametrize("entry", ["executor", "helper"])
def test_retry_exhaustion_keeps_best_candidate_and_same_terminal_state(
    tmp_path, monkeypatch, entry,
):
    env = _host(tmp_path)
    contents = iter(["初稿", "次稿"])
    inspections = iter([
        {"passed": False, "score": 45, "issues": ["初检问题"]},
        {"passed": False, "score": 55, "issues": ["重试后仍需审查"]},
    ])

    def generate(**kwargs):
        return {"success": True, "content": next(contents), "summary": "摘要"}

    env.generator.generate_chapter = generate

    def inspect(**kwargs):
        return dict(next(inspections))

    env.host.quality_inspector.inspect_chapter = inspect

    row, commits = _run_entry(env, entry, monkeypatch, budget=1)

    assert len(commits) == 1
    assert len(set(commits[-1]["attempt_hashes"])) == 2
    assert commits[-1]["content"] == "次稿"
    assert commits[-1]["decision"].score == 55
    assert commits[-1]["decision"].quality_status == "needs_review"
    assert row["quality_status"] == "needs_review"
    assert row["error_type"] == "quality_not_accepted"
    assert env.tracker.calls[-1]["success"] is False
