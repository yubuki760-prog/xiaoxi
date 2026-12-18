"""P349：策略评分、历史统计、目标规划与持久化加载的坏类型安全。"""

import json

from core.evolution_strategy_database import EvolutionStrategyDatabase, StrategyConfig


def _strategy():
    return StrategyConfig("s", {"aggressiveness": 0.5, "context_match": ["都市"]})


def test_record_use_bad_quality_and_counts_stay_finite_nonnegative():
    s = _strategy()
    s.record_use(True, "bad", -3, float("nan"))
    assert s.total_patches_applied == 0
    assert s.total_patches_rejected == 0
    assert s.avg_quality_score == 0.0
    assert s.success_rate == 1.0

    s.record_use(False, 2, 1, 0.8)
    assert 0 <= s.avg_quality_score <= 1
    assert s.effective_score == s.effective_score


def test_history_bad_rows_and_counts_do_not_crash_generation(tmp_path):
    db = EvolutionStrategyDatabase(tmp_path)
    history = [None, {"context_tags": "都市", "applied_count": "bad"}, {"context_tags": "都市"}]
    assert db._best_context_records("都市", history) is None
    assert db._record_success_ratio({"applied_count": -2, "rejected_count": 1}) == 0.0
    assert db._average_record_counts([None, {"applied_count": "3"}]) == (3.0, 0.0)


def test_plan_skips_invalid_goals_and_bad_dependency_containers(tmp_path):
    db = EvolutionStrategyDatabase(tmp_path)
    planned = db.plan_evolution_path([
        None,
        {"name": "g1", "context": None, "priority": "high", "depends_on": None, "conflicts_with": "g2"},
        {"name": "g2", "context": "都市", "depends_on": ["g1", None]},
    ])
    assert [row["goal_name"] for row in planned] == ["g1", "g2"]
    assert planned[0]["priority"] == 5
    assert planned[1]["depends_on"] == ["g1"]


def test_load_non_mapping_strategy_row_does_not_abort_builtins(tmp_path):
    db_dir = tmp_path / "data" / "self_awareness"
    db_dir.mkdir(parents=True)
    (db_dir / "evolution_strategy_db.json").write_text(
        json.dumps({"strategies": {"broken": None, "ok": {"aggressiveness": 0.7}}}),
        encoding="utf-8",
    )
    db = EvolutionStrategyDatabase(tmp_path)
    assert "default" in db._strategies
    assert "ok" in db._strategies
    assert "broken" not in db._strategies


def test_select_with_no_active_strategies_returns_default(tmp_path):
    db = EvolutionStrategyDatabase(tmp_path)
    for strategy in db._strategies.values():
        strategy.is_archived = True
    name, config = db.select_strategy("都市")
    assert name == "default"
    assert isinstance(config, StrategyConfig)
