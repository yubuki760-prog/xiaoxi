"""章节“已存在/可跳过”必须以 accepted 状态与正文 hash 为准。"""
from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

from core.ai_controller_runtime_mixin import AIControllerRuntimeMixin


class _Host(AIControllerRuntimeMixin):
    def _log(self, *_args, **_kwargs):
        return None


def _project(tmp_path, source_status: str, content: str = "第001章\n\n正式正文内容"):
    chapter = tmp_path / "02_章节" / "第001章"
    (chapter / "system").mkdir(parents=True)
    (chapter / "正文.md").write_text(content, encoding="utf-8")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    state = {
        "chapter_num": 1, "source_status": source_status,
        "accepted_hash": digest if source_status.startswith("accepted") else "",
        "projection_hash": digest, "current_content_sha256": digest,
        "quality_status": "passed" if source_status.startswith("accepted") else "unverified",
    }
    (chapter / "system" / "state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8",
    )
    return {"project_dir": str(tmp_path)}


def test_draft_projection_is_not_accepted_and_must_not_skip(tmp_path):
    plan = _project(tmp_path, "draft")
    assert _Host()._chapter_exists(plan, 1) is False


def test_candidate_projection_is_not_accepted_and_must_not_skip(tmp_path):
    plan = _project(tmp_path, "candidate")
    assert _Host()._chapter_exists(plan, 1) is False


def test_accepted_ai_with_matching_hash_skips(tmp_path):
    plan = _project(tmp_path, "accepted_ai")
    assert _Host()._chapter_exists(plan, 1) is True


def test_accepted_state_but_changed_body_does_not_skip(tmp_path):
    plan = _project(tmp_path, "accepted_ai", "原始正式正文")
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.write_text("外部修改后的正文，hash 已变化", encoding="utf-8")
    assert _Host()._chapter_exists(plan, 1) is False


def test_unreadable_state_does_not_treat_body_as_completed(tmp_path):
    plan = _project(tmp_path, "accepted_ai")
    state = tmp_path / "02_章节" / "第001章" / "system" / "state.json"
    state.write_text("{broken", encoding="utf-8")
    assert _Host()._chapter_exists(plan, 1) is False
