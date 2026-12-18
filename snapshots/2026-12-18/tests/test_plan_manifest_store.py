"""Task 3：plan manifest revision/CAS、投影失效重载与崩溃恢复。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from core.plan_manifest import PlanManifestStore, RevisionConflictError


def _values(total=100000, width=2500, chapters=40):
    return {
        "total_word_count": total,
        "words_per_chapter": width,
        "total_chapters": chapters,
    }


def test_create_revision_and_reload(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    manifest = store.create(task_id="t1", values=_values(), sources={}, original_prompt="全文")

    assert manifest["revision"] == 1
    assert manifest["plan_revision"] == 1
    assert manifest["task_id"] == "t1"
    assert manifest["values"]["total_chapters"] == 40
    reloaded = store.load()
    assert reloaded is not None
    assert reloaded["original_prompt"] == "全文"


def test_cas_expected_revision_rejects_stale_writer(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={})
    second = store.update(expected_revision=1, values=_values(500000, 2500, 200))

    assert second["revision"] == 2
    with pytest.raises(RevisionConflictError) as exc:
        store.update(expected_revision=1, values=_values(300000, 3000, 100))
    assert exc.value.expected == 1
    assert exc.value.actual == 2
    current = store.load()
    assert current is not None
    assert current["values"]["total_word_count"] == 500000


def test_effect_key_is_idempotent_within_same_manifest_cas(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={})

    first = store.apply_effect(
        expected_revision=1,
        effect_key="demand-1:set-word-count",
        effect={"type": "plan_numeric_change", "total_word_count": 300000},
        values=_values(300000, 2500, 120),
    )
    replay = store.apply_effect(
        expected_revision=1,
        effect_key="demand-1:set-word-count",
        effect={"type": "plan_numeric_change", "total_word_count": 300000},
        values=_values(300000, 2500, 120),
    )

    assert first["revision"] == 2
    assert replay["revision"] == 2
    assert replay["idempotent_replay"] is True
    current = store.load()
    assert current is not None
    assert len(current["applied_effects"]) == 1


def test_old_projection_cannot_overwrite_new_manifest(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={})
    store.update(expected_revision=1, values=_values(500000, 2500, 200))
    projection = {"plan_revision": 1, "total_word_count": 100000}

    with pytest.raises(RevisionConflictError):
        store.save_projection_if_current(projection, expected_revision=1)

    refreshed = store.refresh_projection(projection)
    assert refreshed["plan_revision"] == 2
    assert refreshed["needs_reload"] is True
    assert refreshed["total_word_count"] == 500000


def test_interrupted_projection_is_rebuilt_from_manifest(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    manifest = store.create(task_id="t1", values=_values(500000, 2500, 200), sources={})
    task_plan_path = tmp_path / "system" / "task_plans" / "t1.json"
    task_plan_path.parent.mkdir(parents=True)
    task_plan_path.write_text(
        json.dumps({"task_id": "t1", "plan_revision": 1, "total_word_count": 100000}),
        encoding="utf-8",
    )

    recovered = store.reconcile_task_plan_file(task_plan_path)

    assert recovered["plan_revision"] == manifest["revision"]
    assert recovered["total_word_count"] == 500000
    on_disk = json.loads(task_plan_path.read_text(encoding="utf-8"))
    assert on_disk["total_word_count"] == 500000


def test_missing_task_plan_rebuild_restores_identity_and_is_updatable(tmp_path: Path) -> None:
    from core.task_planner import TaskPlanner

    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={}, original_prompt="原始需求")
    planner = TaskPlanner(project_dir=str(tmp_path))
    task_plan_path = tmp_path / "system" / "task_plans" / "t1.json"
    assert not task_plan_path.exists()

    rebuilt = planner.get_plan("t1")

    assert rebuilt["task_id"] == "t1"
    assert rebuilt["original_prompt"] == "原始需求"
    assert task_plan_path.is_file()
    assert planner.update_plan("t1", {"project_id": "p1"}) is True
    assert json.loads(task_plan_path.read_text(encoding="utf-8"))["project_id"] == "p1"


def test_task_planner_get_plan_invalidates_stale_projection(tmp_path: Path) -> None:
    from core.task_planner import TaskPlanner

    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={})
    planner = TaskPlanner(project_dir=str(tmp_path))
    planner._save_plan({"task_id": "t1", **_values(), "plan_revision": 1})
    store.update(expected_revision=1, values=_values(500000, 2500, 200))

    loaded = planner.get_plan("t1")

    assert loaded["plan_revision"] == 2
    assert loaded["total_word_count"] == 500000
    assert loaded["total_chapters"] == 200


def test_stale_spec_revision_cannot_overwrite_new_plan_numbers() -> None:
    from core.ai_controller import AIController

    class Planner:
        def _save_plan(self, plan):
            return None

    class Controller:
        task_planner = Planner()

        def _log(self, *_args, **_kwargs):
            return None

    spec = {
        "plan_revision": 1,
        "total_word_count": 100000,
        "total_chapters": 40,
        "_number_sources": {"total_word_count": {"source": "user_explicit"}},
        "genre": "科幻",
    }
    plan = {
        "task_id": "t1", "plan_revision": 2,
        "total_word_count": 500000, "total_chapters": 200,
    }

    controller = cast(Any, Controller())
    AIController._apc_merge_spec_into_task_plan(controller, spec, plan, "t1")

    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 200
    assert plan["genre"] == "科幻"


def test_corrupt_manifest_is_quarantined_not_replaced_with_empty(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)
    path = store.manifest_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{bad json", encoding="utf-8")

    loaded = store.load()

    assert loaded is None
    quarantined = list(path.parent.glob("plan_manifest.json.quarantine.*"))
    assert quarantined
    assert "{bad json" in quarantined[0].read_text(encoding="utf-8")


@pytest.mark.parametrize("crash_point", [
    "before_task_plan", "after_task_plan",
    "before_spec", "after_spec", "before_session", "after_session",
])
def test_real_process_projection_crash_matrix(tmp_path: Path, crash_point: str) -> None:
    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values=_values(), sources={})
    planner_dir = tmp_path / "system" / "task_plans"
    planner_dir.mkdir(parents=True, exist_ok=True)
    plan_path = planner_dir / "t1.json"
    plan_path.write_text(
        json.dumps({"task_id": "t1", **_values(), "plan_revision": 1}), encoding="utf-8",
    )
    spec_path = tmp_path / "system" / "spec_projection.json"
    spec_path.write_text(
        json.dumps({"plan_revision": 1, **_values()}), encoding="utf-8",
    )
    store.update(expected_revision=1, values=_values(500000, 2500, 200))

    worker = r"""
import json, os, sys
from core.plan_manifest import PlanManifestStore
from core.plot_flow_session import PlotFlowSession

root, point, plan_path, spec_path, session_path = sys.argv[1:6]
store = PlanManifestStore(root)
manifest = store.load()
if point == "before_task_plan":
    os._exit(17)
plan = store.reconcile_task_plan_file(plan_path)
if point == "after_task_plan":
    os._exit(17)
if point == "before_spec":
    os._exit(17)
spec = json.load(open(spec_path, encoding="utf-8"))
spec.update(store.refresh_projection(spec))
with open(spec_path, "w", encoding="utf-8") as handle:
    json.dump(spec, handle)
if point == "after_spec":
    os._exit(17)
if point == "before_session":
    os._exit(17)
session = PlotFlowSession.__new__(PlotFlowSession)
session._task_plan = dict(plan)
session._plan_revision = 1
session.reload_plan_revision(manifest)
with open(session_path, "w", encoding="utf-8") as handle:
    json.dump(session._task_plan, handle)
if point == "after_session":
    os._exit(17)
"""
    recovery_worker = r"""
import json, sys
from core.plan_manifest import PlanManifestStore
from core.plot_flow_session import PlotFlowSession
from core.task_planner import TaskPlanner

root, plan_path, spec_path, session_path = sys.argv[1:5]
store = PlanManifestStore(root)
plan = TaskPlanner(project_dir=root).get_plan("t1")
spec = store.refresh_projection(json.load(open(spec_path, encoding="utf-8")))
session = PlotFlowSession.__new__(PlotFlowSession)
session._task_plan = json.load(open(session_path, encoding="utf-8"))
session._task_plan["project_dir"] = root
session._plan_revision = 1
assert session.ensure_current_plan_revision()
for name, projection in (("plan", plan), ("spec", spec), ("session", session._task_plan)):
    assert int(projection["plan_revision"]) == 2, (name, projection)
    assert int(projection["total_word_count"]) == 500000, (name, projection)
    assert int(projection["total_chapters"]) == 200, (name, projection)
"""
    session_path = tmp_path / "system" / "session_projection.json"
    session_path.write_text(
        json.dumps({"plan_revision": 1, **_values()}), encoding="utf-8",
    )
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root), XIAOXI_PROJECT_ROOT=str(tmp_path))
    proc = subprocess.run(
        [sys.executable, "-c", worker, str(tmp_path), crash_point,
         str(plan_path), str(spec_path), str(session_path)],
        cwd=root, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 17, (crash_point, proc.returncode, proc.stderr)

    recovered = subprocess.run(
        [sys.executable, "-c", recovery_worker, str(tmp_path),
         str(plan_path), str(spec_path), str(session_path)],
        cwd=root, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert recovered.returncode == 0, (crash_point, recovered.stdout, recovered.stderr)

    on_disk_plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert on_disk_plan["plan_revision"] == 2
    assert on_disk_plan["total_word_count"] == 500000


def test_create_nonzero_expected_revision_cannot_invent_missing_manifest(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path / "project")
    values = _values()

    with pytest.raises(RevisionConflictError) as exc:
        store.create(task_id="t1", values=values, sources={}, expected_revision=2)

    assert exc.value.expected == 2
    assert exc.value.actual is None
    assert store.load() is None


def test_reconcile_cannot_write_task_projection_outside_plan_dir(tmp_path: Path) -> None:
    project = tmp_path / "project"
    outside = tmp_path / "outside.json"
    store = PlanManifestStore(project)
    store.create(task_id="t1", values=_values(), sources={})

    with pytest.raises(ValueError, match="task plan path"):
        store.reconcile_task_plan_file(outside)

    assert not outside.exists()


@pytest.mark.parametrize("kind", ["traversal", "absolute"])
def test_task_planner_rejects_hostile_id_before_read_or_rebuild(
    tmp_path: Path, kind: str,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside_projection.json"
    task_id = (
        "../../../outside_projection"
        if kind == "traversal"
        else str(outside.with_suffix(""))
    )
    outside.write_text(
        json.dumps({"task_id": task_id, "plan_revision": 0, "marker": "untouched"}),
        encoding="utf-8",
    )
    store = PlanManifestStore(project)
    store.create(task_id="t1", values=_values(), sources={})
    polluted = store.load()
    assert polluted is not None
    polluted["task_id"] = task_id
    store._write(polluted)
    before = outside.read_text(encoding="utf-8")
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=str(project))

    result = planner.get_plan(task_id)
    saved = planner._save_plan({"task_id": task_id, "marker": "must-not-save"})

    assert result == {}
    assert saved is False
    assert outside.read_text(encoding="utf-8") == before


def test_create_rejects_path_like_task_id(tmp_path: Path) -> None:
    store = PlanManifestStore(tmp_path)

    with pytest.raises(ValueError, match="task_id"):
        store.create(task_id="../escape", values=_values(), sources={})

    assert store.load() is None
