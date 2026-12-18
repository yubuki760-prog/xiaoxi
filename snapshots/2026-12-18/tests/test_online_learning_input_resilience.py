"""P298: malformed learning rows must not abort a whole query."""

from __future__ import annotations

import json
from typing import Any

import core.paths as paths_mod
from core.online_learning_router import OnlineLearningRouter


class _KM:
    def __init__(self, hits: list[Any]) -> None:
        self.hits = hits

    def search_knowledge(self, _kw: str, **_kwargs: Any) -> list[Any]:
        return self.hits


class _Engine:
    def __init__(self, experiences: list[Any]) -> None:
        self.experiences = experiences

    def _search_cross_project_experience(self, _query: str) -> list[Any]:
        return self.experiences


def _router(tmp_path: Any, **kwargs: Any) -> OnlineLearningRouter:
    return OnlineLearningRouter(audit_dir=tmp_path / "audit", **kwargs)


def test_local_hits_skip_non_mapping_and_non_finite_confidence(tmp_path: Any) -> None:
    router = _router(
        tmp_path,
        knowledge_manager=_KM(
            [
                None,
                "bad-row",
                {"id": "ok", "topic": "good", "content": "valid summary"},
                {"id": "nan", "topic": "bad", "content": "bad confidence", "confidence": float("nan")},
            ]
        ),
    )

    items = router._search_local_knowledge("python")

    assert [item["knowledge_id"] for item in items] == ["ok", "nan"]
    assert items[1]["confidence"] == 0.6
    assert items[0]["confidence"] == 0.6


def test_cross_project_skips_bad_rows_and_non_string_content(tmp_path: Any) -> None:
    router = _router(
        tmp_path,
        learning_engine=_Engine(
            [
                None,
                {"id": "x1", "topic": "exp", "content": {"nested": "not text"}},
                {"id": "x2", "topic": "good", "content": "usable"},
                "bad",
            ]
        ),
    )
    target: list[dict[str, Any]] = []

    source = router._collect_cross_project_channel("q", target, set(), 5)

    assert source == "cross_project"
    assert [item["knowledge_id"] for item in target] == ["x1", "x2"]
    assert target[0]["summary"] == ""


def test_unmet_need_recovers_from_corrupt_json(tmp_path: Any, monkeypatch: Any) -> None:
    kb = tmp_path / "kb"
    kb.mkdir()
    monkeypatch.setattr(paths_mod, "KNOWLEDGE_BASE_DIR", kb, raising=False)
    (kb / "unmet_knowledge_needs.json").write_text("{broken", encoding="utf-8")
    router = _router(tmp_path)

    router._record_unmet_knowledge_need("new question", {"step": "test"})

    payload = json.loads((kb / "unmet_knowledge_needs.json").read_text(encoding="utf-8"))
    assert [row["query"] for row in payload["needs"]] == ["new question"]
