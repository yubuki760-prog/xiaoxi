"""进化沙箱必须与生产补丁写入语义一致。"""
from __future__ import annotations

import json

from core.evolution_sandbox import EvolutionSandbox


def _sandbox(tmp_path):
    project = tmp_path / "project"
    (project / "core").mkdir(parents=True)
    (project / "core" / "notes.txt").write_text("first", encoding="utf-8")
    workflow = project / "data" / "self_awareness" / "workflow_rules.json"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(json.dumps({
        "keep": 1,
        "writing_steps": [{"id": "old"}],
    }), encoding="utf-8")
    sandbox = EvolutionSandbox(project)
    sandbox.create()
    return sandbox


def test_write_and_append_use_content_and_production_newline(tmp_path):
    sandbox = _sandbox(tmp_path)
    try:
        written = sandbox.validate_patch({
            "file": "core/generated.py",
            "operation": "write_text",
            "content": "VALUE = 2\n",
        })
        assert written.approved is True, written.reason
        assert (sandbox._sandbox_dir / "core" / "generated.py").read_text(
            encoding="utf-8"
        ) == "VALUE = 2\n"

        appended = sandbox.validate_patch({
            "file": "core/notes.txt",
            "operation": "append_text",
            "content": "second",
        })
        assert appended.approved is True, appended.reason
        assert appended.modified_content == "first\nsecond"
    finally:
        sandbox.destroy()


def test_json_write_and_merge_match_production_documents(tmp_path):
    sandbox = _sandbox(tmp_path)
    try:
        merged = sandbox.validate_patch({
            "file": "data/self_awareness/workflow_rules.json",
            "operation": "merge_json",
            "content": {
                "new": 2,
                "writing_steps": [{"id": "new"}],
            },
        })
        assert merged.approved is True, merged.reason
        target = sandbox._sandbox_dir / "data" / "self_awareness" / "workflow_rules.json"
        data = json.loads(target.read_text(encoding="utf-8"))
        assert data["keep"] == 1
        assert data["new"] == 2
        assert [step["id"] for step in data["writing_steps"]] == ["old", "new"]

        written = sandbox.validate_patch({
            "file": "data/native_engine/new_state.json",
            "operation": "write_json",
            "content": {"ok": True},
        })
        assert written.approved is True, written.reason
        new_target = sandbox._sandbox_dir / "data" / "native_engine" / "new_state.json"
        assert json.loads(new_target.read_text(encoding="utf-8")) == {"ok": True}
    finally:
        sandbox.destroy()
