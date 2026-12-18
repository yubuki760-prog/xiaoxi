"""sessionctl status 瘦身：默认视图隐藏 48h 未更新的 blocked_external 归档。"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "sessionctl.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("tools_sessionctl_status_slim", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ctl = _load_tool()


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    for name in ("core", "docs", "tools", "tests"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "docs" / "spec.md").write_text("spec-v1\n", encoding="utf-8")
    (root / "core" / "a.py").write_text("one\n", encoding="utf-8")
    return root


@pytest.fixture()
def store(tmp_path: Path, project: Path):
    return ctl.ControlStore(tmp_path / "control", project_root=project)


def _start(store, sid: str, task: str):
    return store.start(
        task=task, title="测试任务", role="worker", session_id=sid,
        spec="docs/spec.md", tasks=None, handoffs=[], next_action="下一步",
        base_snapshot=None, hash_paths=["docs/spec.md"],
    )


def test_status_hides_stale_blocked_external_by_default(store):
    _start(store, sid="fresh", task="fresh-task")
    store.block("fresh", reason="近阻塞", external=True)
    _start(store, sid="old", task="old-task")
    store.block("old", reason="陈旧阻塞", external=True)
    path = store.home / "sessions" / "old.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    stale_ts = (datetime.now(UTC) - timedelta(hours=72)).isoformat()
    doc["updated_at"] = stale_ts
    doc["last_heartbeat_at"] = stale_ts
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    slim = store.status(include_all=False)
    ids = {item["session_id"] for item in slim["sessions"]}
    assert "fresh" in ids
    assert "old" not in ids, "陈旧 blocked_external 不应出现在默认视图"
    assert slim["hidden_stale"] == 1
    # active 键语义不变：仍含全部非终态
    assert {item["session_id"] for item in slim["active"]} >= {"fresh", "old"}
    full = store.status(include_all=True)
    assert {item["session_id"] for item in full["sessions"]} >= {"fresh", "old"}
