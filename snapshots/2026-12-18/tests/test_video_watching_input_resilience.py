"""P300: malformed video cards, samples and reports must not abort learning sessions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.video_watching_session import (
    VideoWatchingSession,
    _format_seconds,
    load_videos_from_report,
)


class _Store:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def ingest_news_items(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        return {"success": True, "indexed_count": len(items), "total_count": len(items)}


def _session(tmp_path: Path) -> VideoWatchingSession:
    session = VideoWatchingSession(tmp_path)
    session.knowledge_store = _Store(tmp_path)  # type: ignore[assignment]
    return session


def test_collect_evidence_skips_bad_samples_and_nonfinite_time(tmp_path: Path) -> None:
    session = _session(tmp_path)

    evidence, times = session._collect_watch_evidence(
        {
            "samples": [
                None,
                "bad",
                {"point": "开头", "current_time": float("nan"), "text": "ok"},
                {"point": "中段", "current_time": 12, "text": "evidence"},
            ],
            "page_text": ["not", "text"],
        }
    )

    assert times == ["开头:00:00", "中段:00:12"]
    assert evidence == ["ok", "evidence"]


def test_video_rank_bad_value_falls_back(tmp_path: Path) -> None:
    session = _session(tmp_path)

    assert session._video_rank({"rank": "bad"}, 3) == 3
    assert session._video_rank({"rank": "2"}, 3) == 2


def test_run_skips_non_mapping_videos(tmp_path: Path) -> None:
    session = _session(tmp_path)
    videos: list[Any] = [None, "bad", {"title": "", "url": "not-a-url"}]

    report = session.run(videos)  # type: ignore[arg-type]

    assert report["requested_count"] == 3
    assert report["completed_count"] == 0
    assert report["error_count"] == 3


def test_load_videos_from_corrupt_report_returns_empty(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    path.write_text("{broken", encoding="utf-8")
    assert load_videos_from_report(path) == []

    path.write_text(json.dumps({"videos": [None, "bad", {"title": "ok"}]}), encoding="utf-8")
    assert load_videos_from_report(path) == [{"title": "ok"}]


def test_format_seconds_handles_bad_values() -> None:
    assert _format_seconds(float("inf")) == "00:00"  # type: ignore[arg-type]
    assert _format_seconds("bad") == "00:00"  # type: ignore[arg-type]
