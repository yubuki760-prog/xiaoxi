"""文档权威绑定：current/historical 不能同时指向同一路径。"""
from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from typing import Any, cast

import pytest

from tools import session_cli_commands
from tools import session_decision_documents as documents
from tools.session_control_store import ControlError


class _Store:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.documents_path = root / "documents.json"
        self.documents: dict = {}

    def normalize_path(self, path: str) -> str:
        return path.replace("\\", "/")

    def _global_lock(self):
        return nullcontext()

    def bind_doc(self, task: str, kind: str, path: str, decision_id: str, status: str) -> dict:
        active_ids = {decision_id}
        return documents.bind_doc(self, task, kind, path, decision_id, status, active_ids)

    def read_documents(self) -> dict:
        return self.documents

    def _write_json(self, path: Path, payload: dict) -> None:
        self.documents = payload


def test_marking_current_document_historical_is_rejected(tmp_path):
    store = _Store(tmp_path)
    store.documents = {
        "task-1": {"current_spec": "docs/spec.md", "superseded_documents": []},
    }

    with pytest.raises(ControlError, match="先绑定替代当前文档"):
        documents.bind_doc(
            store, "task-1", "spec", "docs/spec.md", "D-1", "historical", {"D-1"},
        )

    assert store.documents["task-1"]["current_spec"] == "docs/spec.md"
    assert documents.document_authority(store, "task-1", "spec", "docs/spec.md") == "current"


def test_historical_non_current_document_remains_historical(tmp_path):
    store = _Store(tmp_path)
    store.documents = {
        "task-1": {"current_spec": "docs/new.md", "superseded_documents": []},
    }

    record = documents.bind_doc(
        store, "task-1", "spec", "docs/old.md", "D-1", "historical", {"D-1"},
    )

    assert record["current_spec"] == "docs/new.md"
    assert documents.document_authority(store, "task-1", "spec", "docs/old.md") == "historical"


def test_bind_doc_cli_reports_historical_path_not_current_pointer(tmp_path, capsys):
    store = _Store(tmp_path)
    store.documents = {
        "task-1": {"current_spec": "docs/new.md", "superseded_documents": []},
    }
    args = type("Args", (), {
        "task": "task-1", "kind": "spec", "path": "docs/old.md",
        "decision": "D-1", "status": "historical",
    })()

    result = session_cli_commands._bind_doc(cast(Any, store), args)
    output = capsys.readouterr().out

    assert result == 0
    assert "DOC-HISTORICAL task-1 spec=docs/old.md" in output
    assert "DOC-BOUND" not in output
    assert "docs/new.md" not in output
