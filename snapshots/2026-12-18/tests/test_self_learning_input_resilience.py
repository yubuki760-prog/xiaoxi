"""P348：学习历史、统计与首轮调度对损坏数据/坏返回保持可观测且不中断。"""

import json

from core.self_learning_engine import SelfLearningEngine


def _engine(tmp_path):
    engine = object.__new__(SelfLearningEngine)
    engine.learning_log_file = str(tmp_path / "learning_history.json")
    engine.experience_db_dir = str(tmp_path)
    engine.learning_logs = []
    engine._log = lambda *args, **kwargs: None
    return engine


def test_load_history_non_dict_root_and_non_list_logs_become_empty(tmp_path):
    engine = _engine(tmp_path)
    for payload in ([], {"logs": None}, {"logs": [None, {"success": True}]}):
        (tmp_path / "learning_history.json").write_text(json.dumps(payload), encoding="utf-8")
        engine._load_learning_history()
        assert isinstance(engine.learning_logs, list)
    assert engine.learning_logs == [{"success": True}]


def test_statistics_skip_bad_rows_and_non_numeric_time(tmp_path):
    engine = _engine(tmp_path)
    (tmp_path / "learning_history.json").write_text(
        json.dumps({"logs": [
            None,
            {"success": True, "method_name": "web", "time_spent_minutes": "bad"},
            {"success": False, "method_name": None, "time_spent_minutes": 2},
            {"success": "yes", "method_name": "web", "time_spent_minutes": 1.5},
        ]}),
        encoding="utf-8",
    )
    stats = engine.get_learning_statistics()
    assert stats["total_learning_sessions"] == 3
    assert stats["success_rate"] == 1 / 3
    assert stats["avg_time_minutes"] == 1.17
    assert stats["by_method"]["web"] == {"total": 2, "success": 1}
    assert stats["by_method"]["unknown"]["total"] == 1


def test_experience_count_bad_container_returns_zero(tmp_path):
    engine = _engine(tmp_path)
    (tmp_path / "experience_index.json").write_text(json.dumps({"experiences": None}), encoding="utf-8")
    assert engine._count_cross_project_experiences() == 0


def test_corrupt_log_root_does_not_block_new_log_persistence(tmp_path):
    engine = _engine(tmp_path)
    (tmp_path / "learning_history.json").write_text(json.dumps([]), encoding="utf-8")
    engine._save_learning_log({"type": "new_signal", "success": True})
    saved = json.loads((tmp_path / "learning_history.json").read_text(encoding="utf-8"))
    assert isinstance(saved, dict)
    assert [row["type"] for row in saved["logs"]] == ["new_signal"]


def test_initial_learning_skips_non_mapping_goal_and_bad_subresult(monkeypatch, tmp_path):
    engine = _engine(tmp_path)
    engine.learning_logs = []
    monkeypatch.setattr(engine, "is_first_run_completed", lambda: False)
    monkeypatch.setattr(engine, "get_initial_learning_goals", lambda: [None, {"id": "g1", "type": "basic_capabilities"}])
    monkeypatch.setattr(engine, "_learn_basic_capabilities", lambda: None)
    monkeypatch.setattr(engine, "mark_first_run_done", lambda: None)
    monkeypatch.setattr(engine, "_save_learning_log", lambda entry: None)
    monkeypatch.setattr("core.config.ENABLE_SELF_LEARNING_LLM", False, raising=False)
    result = engine.perform_initial_learning(time_budget_minutes=10)
    assert result["goals_total"] == 2
    assert result["goals_failed"] == 2
    assert result["success"] is False
