"""P296: malformed external knowledge payloads must not abort a whole batch."""

from __future__ import annotations

from typing import Any

from core.programming_knowledge_hub import ProgrammingKnowledgeHub


class _Response:
    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


class _Session:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def get(self, *_args: Any, **_kwargs: Any) -> _Response:
        return _Response(self.payload)


def test_save_batch_skips_non_mapping_and_sanitizes_fields() -> None:
    hub = ProgrammingKnowledgeHub()

    saved = hub.save_to_knowledge_base(
        [
            "not-a-mapping",
            None,
            {
                "title": "valid",
                "summary": "kept",
                "confidence": 7,
                "metadata": ["not", "pairs"],
            },
        ]
    )

    assert len(saved) == 1
    assert saved[0].title == "valid"
    assert saved[0].confidence == 1.0
    assert saved[0].metadata == {}


def test_github_search_ignores_non_list_items_and_non_mapping_repos() -> None:
    hub = ProgrammingKnowledgeHub(
        session=_Session({"items": [None, "bad", {"full_name": "ok/repo"}]})
    )

    items = hub.search_github_repositories("python")

    assert len(items) == 1
    assert items[0].title == "GitHub: ok/repo"

    hub.session = _Session({"items": {"full_name": "not-a-list"}})
    assert hub.search_github_repositories("python") == []


def test_decode_github_content_falls_back_on_invalid_base64() -> None:
    hub = ProgrammingKnowledgeHub()

    text = hub._decode_github_content(
        {"encoding": "base64", "content": "中文不是 ASCII base64"}
    )

    assert text == "中文不是 ASCII base64"
