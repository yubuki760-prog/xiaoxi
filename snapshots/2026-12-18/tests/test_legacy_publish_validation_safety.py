"""发布约束与学习闭环统计的远古入口回归。"""

import json

import pytest

from core.learning_loop_validator import LearningLoopValidator
from core.long_form_publish_queue import ChapterReleaseConstraint, build_release_queue


@pytest.mark.parametrize(
    "constraint",
    [
        ChapterReleaseConstraint(chapters_per_batch=0),
        ChapterReleaseConstraint(chapters_per_batch=-1),
        ChapterReleaseConstraint(max_words_per_batch=0),
        ChapterReleaseConstraint(max_words_per_batch=-1),
        ChapterReleaseConstraint(release_time="25:99"),
    ],
)
def test_invalid_release_constraints_are_rejected(constraint):
    with pytest.raises(ValueError, match=r"必须|非法"):
        build_release_queue([{"index": 1, "word_count": 10}], constraint)


def test_optional_zero_means_unlimited_only_for_plugin(monkeypatch, tmp_path):
    from plugins.novel_platform_publish_plugin import NovelPlatformPublishPlugin

    plugin = NovelPlatformPublishPlugin()
    assert plugin._build_release_constraint({"chapters_per_batch": 0}).chapters_per_batch is None
    with pytest.raises(ValueError, match="必须"):
        plugin._build_release_constraint({"chapters_per_batch": -1}).validate()
    with pytest.raises(ValueError, match="非法"):
        plugin._build_release_constraint({"release_time": "soon"}).validate()


def test_plugin_rejects_invalid_constraint_before_packaging(tmp_path, monkeypatch):
    from plugins.novel_platform_publish_plugin import NovelPlatformPublishPlugin

    plugin = NovelPlatformPublishPlugin()
    monkeypatch.setattr(plugin, "_discover_chapters", lambda _path: [{"index": 1}])

    result = plugin.prepare_long_form_publish_package({
        "project_dir": str(tmp_path),
        "book_title": "测试作品",
        "chapters_per_batch": -3,
    })

    assert result["success"] is False
    assert "发布约束无效" in result["message"]


def test_validation_stats_count_anomalous_items_not_issue_types(tmp_path):
    validator = LearningLoopValidator(tmp_path)
    ranking = [{
        "ticker": "600000",
        "short_term_score_3d": 90,
        "long_term_score_15d": 120,
        "future_instability_score": 10,
        "scoring_architecture_version": "v2",
    }]

    result = validator.validate(ranking)
    stats = validator.get_stats()

    assert result["anomaly_count"] == 1
    assert stats["total_anomalies"] == 1
    assert stats["total_items"] == 1
    assert stats["total_valid"] == 0
    assert json.loads(validator.stats_file.read_text(encoding="utf-8"))["total_anomalies"] == 1
