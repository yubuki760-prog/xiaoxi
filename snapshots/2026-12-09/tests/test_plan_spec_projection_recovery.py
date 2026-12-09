"""plan manifest ↔ spec/task_plan：revision 边界与真实 planner 恢复契约。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from core.plan_manifest import PlanManifestStore
from core.project_creation_service import CreationApplicationService
from core.spec_persistence_manager import SpecPersistenceManager
from core.task_planner import TaskPlanner


class _Planner:
    def __init__(self, plan: dict[str, Any] | None = None) -> None:
        self.plan = dict(plan or {})
        self.saved: list[dict[str, Any]] = []

    def _save_plan(self, plan: dict[str, Any]) -> bool:
        self.saved.append(dict(plan))
        self.plan = dict(plan)
        return True


class _Owner:
    def __init__(self, planner: Any = None) -> None:
        self.task_planner = planner or _Planner()
        self.logs: list[tuple[str, str]] = []

    def _log(self, message: str, level: str = "INFO") -> None:
        self.logs.append((str(message), level))


def _service(planner: Any = None) -> CreationApplicationService:
    return CreationApplicationService(_Owner(planner))


def _sources(*, total: str = "user_explicit", width: str = "default", chapters: str = "derived"):
    return {
        "total_word_count": {"source": total, "locked": total == "user_explicit"},
        "words_per_chapter": {"source": width, "locked": width == "user_explicit"},
        "total_chapters": {"source": chapters, "locked": chapters == "user_explicit"},
    }


def _spec(revision: Any, **values: Any) -> dict[str, Any]:
    data = {
        "genre": "悬疑",
        "total_word_count": 100000,
        "words_per_chapter": 2500,
        "total_chapters": 40,
        "_number_sources": _sources(total="user_explicit", width="user_explicit", chapters="user_explicit"),
    }
    data.update(values)
    if revision != "__missing__":
        data["plan_revision"] = revision
    return data


def test_first_creation_without_current_revision_accepts_spec_numbers() -> None:
    planner = _Planner()
    service = _service(planner)
    plan = {"task_id": "t1", "title": "推断书名"}

    service.merge_spec_into_task_plan(_spec("__missing__"), plan, "t1")

    assert plan["total_word_count"] == 100000
    assert plan["total_chapters"] == 40
    assert plan["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert planner.saved == [plan]


@pytest.mark.parametrize("revision", [1, 2, "__missing__"])
def test_manifest_backed_merge_never_accepts_conflicting_spec_numbers(tmp_path, revision) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(
        task_id="t1",
        values={"total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40},
        sources=_sources(),
    )
    store.update(
        expected_revision=1,
        values={"total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200},
    )
    owner = _Owner()
    owner.current_project_dir_path = str(tmp_path)
    service = CreationApplicationService(owner)
    current_sources = _sources()
    plan = {
        "task_id": "t1", "plan_revision": 2,
        "total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200,
        "_number_sources": current_sources,
    }

    service.merge_spec_into_task_plan(_spec(revision), plan, "t1")

    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 200
    assert plan["_number_sources"] == current_sources


def test_real_task_planner_rebuilds_stale_unversioned_spec_after_save(tmp_path) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(
        task_id="t1",
        values={"total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40},
        sources=_sources(),
    )
    store.update(
        expected_revision=1,
        values={"total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200},
    )
    planner = TaskPlanner(project_dir=str(tmp_path))
    plan = {
        "task_id": "t1", "project_dir": str(tmp_path), "plan_revision": 1,
        "total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40,
        "_number_sources": _sources(),
    }
    service = _service(planner)

    service.merge_spec_into_task_plan(_spec("__missing__"), plan, "t1")

    assert plan["total_word_count"] == 500000
    assert plan["plan_revision"] == 2
    loaded = planner.get_plan("t1")
    assert loaded["plan_revision"] == 2
    assert loaded["total_word_count"] == 500000
    assert loaded["total_chapters"] == 200
    on_disk = json.loads(
        (tmp_path / "system" / "task_plans" / "t1.json").read_text(encoding="utf-8")
    )
    assert on_disk["total_word_count"] == 500000
    assert on_disk["plan_revision"] == 2


def test_persist_spec_refreshes_from_active_manifest_before_write(tmp_path) -> None:
    store = PlanManifestStore(tmp_path)
    sources = _sources()
    store.create(
        task_id="t1",
        values={"total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40},
        sources=sources,
    )
    store.update(
        expected_revision=1,
        values={"total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200},
    )
    manager = SpecPersistenceManager(tmp_path / "app_root")
    owner = _Owner()
    owner.spec_persistence = manager
    owner._pending_spec_id = None
    owner._pending_user_prompt = ""
    owner._current_active_task_plan = {
        "task_id": "t1", "project_dir": str(tmp_path), "plan_revision": 2,
    }
    service = CreationApplicationService(owner)

    spec_id = service._persist_spec(_spec("__missing__"), stage="confirmed", source="user_confirm")

    assert spec_id == owner._pending_spec_id
    stored = manager.load_spec(spec_id)
    assert stored is not None
    assert stored["plan_revision"] == 2
    assert stored["total_word_count"] == 500000
    assert stored["total_chapters"] == 200
    assert stored["_number_sources"] == sources


def test_persist_spec_with_none_prompt_still_saves(tmp_path) -> None:
    manager = SpecPersistenceManager(tmp_path / "app_root")
    owner = _Owner()
    owner.spec_persistence = manager
    owner._pending_spec_id = None
    owner._pending_user_prompt = None
    service = CreationApplicationService(owner)

    spec_id = service._persist_spec(_spec("__missing__"), stage="confirmed")

    assert spec_id
    assert manager.load_spec(spec_id) is not None


def test_confirm_commit_uses_original_prompt_for_persistence(tmp_path, monkeypatch) -> None:
    manager = SpecPersistenceManager(tmp_path / "app_root")
    owner = _Owner()
    owner.spec_persistence = manager
    owner._pending_spec_id = None
    owner._pending_user_prompt = None
    owner._sanitize_extracted_spec = lambda spec, **_kwargs: spec
    service = CreationApplicationService(owner)
    captured = {}

    def fake_persist(spec, *, stage, source):
        captured["stage"] = stage
        captured["source"] = source
        captured["prompt"] = owner._pending_user_prompt
        return "spec-test"

    monkeypatch.setattr(service, "_persist_spec", fake_persist)
    spec = _spec("__missing__")

    returned = service.confirm_commit(spec, "向导生成的原始需求", "确认创建")

    assert returned is spec
    assert captured == {
        "stage": "confirmed",
        "source": "user_confirm",
        "prompt": "向导生成的原始需求",
    }


_WORKER = r"""
import json, os, sys
from pathlib import Path

root, point, spec_root = sys.argv[1:4]
root = Path(root)

if point.startswith("plan_"):
    from core.task_planner import TaskPlanner
    original_replace = os.replace

    def crashing_replace(src, dst):
        if str(dst).endswith("t1.json"):
            if point == "plan_after_replace":
                original_replace(src, dst)
            os._exit(17)
        return original_replace(src, dst)

    if point in {"plan_before_replace", "plan_after_replace"}:
        os.replace = crashing_replace
    planner = TaskPlanner(project_dir=str(root))
    plan = planner.get_plan("t1")
    plan.update({
        "genre": "悬疑", "plan_revision": 1,
        "total_word_count": 100000, "words_per_chapter": 2500,
        "total_chapters": 40,
    })
    planner._save_plan(plan)
    raise SystemExit(18)

from core.spec_persistence_manager import SpecPersistenceManager
manager = SpecPersistenceManager(spec_root)
sid = "spec-crash"
spec = {
    "title": "旧书名", "genre": "悬疑", "plan_revision": 1,
    "total_word_count": 100000, "total_chapters": 40,
}
if point == "spec_version_snapshot":
    original = manager._write_json

    def crash_snapshot(path, data):
        if "versions" in Path(path).parts:
            os._exit(17)
        return original(path, data)

    manager._write_json = crash_snapshot
    manager.update_spec(sid, {"title": "新书名", "total_word_count": 500000})
elif point in {"spec_before_data_replace", "spec_after_data_replace"}:
    original = manager._write_bytes

    def crash_data(path, data):
        if Path(path).name == "spec_data.json":
            if point == "spec_after_data_replace":
                original(path, data)
            os._exit(17)
        return original(path, data)

    manager._write_bytes = crash_data
    manager.update_spec(sid, {"title": "崩溃新书名", "total_word_count": 500000})
elif point in {"spec_before_meta_replace", "spec_after_meta_replace"}:
    original = manager._write_json
    fired = []

    def crash_meta(path, data):
        if Path(path).name == "spec_meta.json" and not fired:
            fired.append(True)
            if point == "spec_after_meta_replace":
                original(path, data)
            os._exit(17)
        return original(path, data)

    manager._write_json = crash_meta
    manager.update_spec(sid, {"title": "崩溃新书名", "total_word_count": 500000})
else:
    raise SystemExit(19)
raise SystemExit(20)
"""

_RECOVERY = r"""
import json, sys
from pathlib import Path

root, spec_root = sys.argv[1:3]
root = Path(root)
from core.plan_manifest import PlanManifestStore
from core.project_creation_service import CreationApplicationService
from core.spec_persistence_manager import SpecPersistenceManager
from core.task_planner import TaskPlanner

planner = TaskPlanner(project_dir=str(root))
plan = planner.get_plan("t1")
assert plan["plan_revision"] == 2, plan
assert plan["total_word_count"] == 500000, plan
assert plan["total_chapters"] == 200, plan

class Owner:
    task_planner = planner
    spec_persistence = SpecPersistenceManager(spec_root)
    _pending_spec_id = "spec-crash"
    _pending_user_prompt = ""
    _current_active_task_plan = plan
    current_project_dir_path = str(root)
    def _log(self, message, level="INFO"):
        pass

body = root / "02_章节" / "第001章" / "正文.md"
assert body.read_text(encoding="utf-8") == "已写正文，不得回改。"

owner = Owner()
service = CreationApplicationService(owner)
spec = service._recover_disk_fallback(None)
assert spec is not None, "崩溃后必须能从 pending_specs 恢复 spec"
merged = dict(plan)
service.merge_spec_into_task_plan(spec, merged, "t1")
assert merged["total_word_count"] == 500000, merged
assert merged["total_chapters"] == 200, merged

reloaded = planner.get_plan("t1")
from core.plot_flow_session import PlotFlowSession
real_session = PlotFlowSession.__new__(PlotFlowSession)
real_session._task_plan = dict(reloaded)
real_session._plan_revision = 1
assert real_session.ensure_current_plan_revision()
assert real_session._task_plan["words_per_chapter"] == 2500
assert body.read_text(encoding="utf-8") == "已写正文，不得回改。"
print(json.dumps({"ok": True, "spec_title": spec.get("title", "")}, ensure_ascii=False))
"""


@pytest.mark.parametrize("crash_point", [
    "plan_before_replace", "plan_after_replace",
    "spec_version_snapshot", "spec_before_data_replace", "spec_after_data_replace",
    "spec_before_meta_replace", "spec_after_meta_replace",
])
def test_real_process_projection_write_crash_matrix(tmp_path, crash_point) -> None:
    store = PlanManifestStore(tmp_path)
    sources = _sources()
    store.create(
        task_id="t1",
        values={"total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40},
        sources=sources,
    )
    store.update(
        expected_revision=1,
        values={"total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200},
    )
    planner = TaskPlanner(project_dir=str(tmp_path))
    plan = {
        "task_id": "t1", "project_dir": str(tmp_path), "plan_revision": 2,
        "total_word_count": 500000, "words_per_chapter": 2500, "total_chapters": 200,
        "_number_sources": sources,
    }
    assert planner._save_plan(plan)
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.parent.mkdir(parents=True)
    body.write_text("已写正文，不得回改。", encoding="utf-8")

    spec_root = tmp_path / "app_root"
    manager = SpecPersistenceManager(spec_root)
    manager.save_spec(
        {
            "title": "旧书名", "genre": "悬疑", "plan_revision": 1,
            "total_word_count": 100000, "total_chapters": 40,
        },
        spec_id="spec-crash",
    )

    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root), XIAOXI_PROJECT_ROOT=str(tmp_path))
    proc = subprocess.run(
        [sys.executable, "-c", _WORKER, str(tmp_path), crash_point, str(spec_root)],
        cwd=root, env=env, capture_output=True, text=True, timeout=40, check=False,
    )
    assert proc.returncode == 17, (crash_point, proc.returncode, proc.stdout, proc.stderr)

    recovered = subprocess.run(
        [sys.executable, "-c", _RECOVERY, str(tmp_path), str(spec_root)],
        cwd=root, env=env, capture_output=True, text=True, timeout=40, check=False,
    )
    assert recovered.returncode == 0, (crash_point, recovered.stdout, recovered.stderr)
    result = json.loads(recovered.stdout.strip().splitlines()[-1])
    assert result["ok"] is True
