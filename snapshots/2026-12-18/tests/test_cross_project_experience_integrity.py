from __future__ import annotations

import json

from core.self_learning_experience_mixin import SelfLearningExperienceMixin
from core.self_learning_initial_mixin import SelfLearningInitialMixin


class _ExperienceHarness(SelfLearningExperienceMixin):
    def __init__(self, directory):
        self.experience_db_dir = str(directory)
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))


def _write(directory, payload):
    path = directory / "experience_index.json"
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_corrupt_json_returns_empty_and_preserves_file(tmp_path):
    path = _write(tmp_path, "{not json")
    harness = _ExperienceHarness(tmp_path)

    result = harness.save_cross_project_experience(
        "project", "有效主题长度超过十个字符", "有效解决方案内容也超过十个字符",
    )

    assert result == ""
    assert path.read_text(encoding="utf-8") == "{not json"


def test_null_experience_list_is_not_silently_replaced(tmp_path):
    path = _write(tmp_path, {"experiences": None})
    harness = _ExperienceHarness(tmp_path)

    result = harness.save_cross_project_experience(
        "project", "有效主题长度超过十个字符", "有效解决方案内容也超过十个字符",
    )

    assert result == ""
    assert json.loads(path.read_text(encoding="utf-8")) == {"experiences": None}


def test_valid_experience_is_appended_and_pruned_to_limit(tmp_path):
    path = _write(tmp_path, {"experiences": [{"id": "old"}]})
    harness = _ExperienceHarness(tmp_path)

    result = harness.save_cross_project_experience(
        "project", "有效主题长度超过十个字符", "有效解决方案内容也超过十个字符",
    )

    data = json.loads(path.read_text(encoding="utf-8"))
    assert result
    assert len(data["experiences"]) == 2
    assert data["experiences"][-1]["id"] == result


def test_confidence_update_skips_malformed_records(tmp_path):
    path = _write(tmp_path, {"experiences": [
        "bad",
        {"id": "other"},
        {"id": "target", "success_count": 1, "fail_count": 0},
    ]})
    harness = _ExperienceHarness(tmp_path)

    harness.update_experience_confidence("target", True)

    records = json.loads(path.read_text(encoding="utf-8"))["experiences"]
    target = next(item for item in records if isinstance(item, dict) and item.get("id") == "target")
    assert target["usage_count"] == 1
    assert target["success_count"] == 2


class _InitialLearningHarness(SelfLearningInitialMixin):
    def __init__(self, directory):
        self.experience_db_dir = str(directory)
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))


def test_initial_experience_goal_reads_canonical_index(tmp_path):
    _write(tmp_path, {"experiences": [{"id": "one"}, {"id": "two"}]})
    harness = _InitialLearningHarness(tmp_path)

    result = harness._init_cross_project_experience()

    assert result == {"success": True, "count": 2}


def test_initial_experience_goal_reports_corrupt_index(tmp_path):
    path = _write(tmp_path, "{broken")
    harness = _InitialLearningHarness(tmp_path)

    result = harness._init_cross_project_experience()

    assert result["success"] is False
    assert result["count"] == 0
    assert path.read_text(encoding="utf-8") == "{broken"


def test_initial_experience_goal_reads_legacy_filename_only_without_index(tmp_path):
    legacy = tmp_path / "cross_project_experiences.json"
    legacy.write_text(json.dumps({"experiences": [{"id": "legacy"}]}), encoding="utf-8")
    index = tmp_path / "experience_index.json"
    index.write_text(json.dumps({"experiences": [{"id": "canonical"}]}), encoding="utf-8")
    harness = _InitialLearningHarness(tmp_path)

    result = harness._init_cross_project_experience()

    assert result == {"success": True, "count": 1}
    assert json.loads(index.read_text(encoding="utf-8"))["experiences"][0]["id"] == "canonical"
