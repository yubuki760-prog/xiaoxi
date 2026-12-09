"""元进化历史计分回归：防止同一升级记录被重复累计。"""

import json

from core.meta_evolution_engine import MetaEvolutionEngine
from core.upgrade_memory import UpgradeMemory


def _history(*items):
    return [
        {
            "created_at": f"2026-12-09T10:00:{index:02d}",
            "strategy_used": "patch",
            "applied_count": applied,
            "rejected_count": 0,
            "run_detection": {"success": True},
            "user_requirement": f"需求{index}",
        }
        for index, applied in items
    ]


def test_same_history_is_scored_only_once(tmp_path):
    engine = MetaEvolutionEngine(tmp_path)
    history = _history((1, 2))

    engine.analyze_and_optimize(history, {})
    engine.analyze_and_optimize(history, {})

    score = engine.get_strategy_scores()["patch"]
    assert score["total_attempts"] == 1
    assert score["successful_attempts"] == 1


def test_checkpoint_survives_restart_and_only_new_record_is_scored(tmp_path):
    first = MetaEvolutionEngine(tmp_path)
    first.analyze_and_optimize(_history((1, 2)), {})

    second = MetaEvolutionEngine(tmp_path)
    second.analyze_and_optimize(_history((1, 2), (2, 3)), {})

    score = second.get_strategy_scores()["patch"]
    assert score["total_attempts"] == 2
    assert len(second.get_meta_history()) <= 20


def test_legacy_inflated_scores_rebuild_once_with_backup(tmp_path):
    db_dir = tmp_path / "data" / "self_awareness"
    db_dir.mkdir(parents=True)
    db_path = db_dir / "meta_evolution_db.json"
    db_path.write_text(
        json.dumps({
            "strategy_scores": {
                "patch": {"total_attempts": 50, "successful_attempts": 50}
            }
        }),
        encoding="utf-8",
    )

    engine = MetaEvolutionEngine(tmp_path)
    history = _history((1, 2))
    engine.analyze_and_optimize(history, {})
    engine.analyze_and_optimize(history, {})

    assert engine.get_strategy_scores()["patch"]["total_attempts"] == 1
    assert len(list(db_dir.glob("meta_evolution_db.json.pre_history_rebuild-*"))) == 1

    restarted = MetaEvolutionEngine(tmp_path)
    restarted.analyze_and_optimize(history, {})
    assert restarted.get_strategy_scores()["patch"]["total_attempts"] == 1
    assert len(list(db_dir.glob("meta_evolution_db.json.pre_history_rebuild-*"))) == 1


def test_score_trend_and_prediction_accuracy_are_persisted(tmp_path):
    engine = MetaEvolutionEngine(tmp_path)
    history = _history((1, 2), (2, 0))
    engine.analyze_and_optimize(history, {})
    before = engine.get_strategy_scores()["patch"]

    restored = MetaEvolutionEngine(tmp_path).get_strategy_scores()["patch"]

    assert restored["score_trend"] == before["score_trend"]
    assert restored["prediction_accuracy"] == before["prediction_accuracy"]


def test_repeated_analysis_does_not_reoptimize_without_new_records(tmp_path):
    engine = MetaEvolutionEngine(tmp_path)
    history = _history(*((index, 1) for index in range(1, 16)))

    first = engine.analyze_and_optimize(history, {})
    params = engine.get_self_optimization_params()
    second = engine.analyze_and_optimize(history, {})

    assert first["self_optimization"]["params_changed"] in {True, False}
    assert second["self_optimization"]["changes_summary"] == "没有新增历史记录"
    assert engine.get_self_optimization_params() == params


def test_empty_history_does_not_wipe_uncheckpointed_scores(tmp_path):
    db_dir = tmp_path / "data" / "self_awareness"
    db_dir.mkdir(parents=True)
    (db_dir / "meta_evolution_db.json").write_text(
        json.dumps({"strategy_scores": {"patch": {"total_attempts": 7}}}),
        encoding="utf-8",
    )

    engine = MetaEvolutionEngine(tmp_path)
    engine.analyze_and_optimize([], {})

    assert engine.get_strategy_scores()["patch"]["total_attempts"] == 7
    assert engine._history_rebuild_required is True


def test_corrupt_database_is_not_overwritten(tmp_path):
    db_dir = tmp_path / "data" / "self_awareness"
    db_dir.mkdir(parents=True)
    db_path = db_dir / "meta_evolution_db.json"
    db_path.write_text("{broken", encoding="utf-8")

    engine = MetaEvolutionEngine(tmp_path)
    engine.analyze_and_optimize(_history((1, 2)), {})

    assert db_path.read_text(encoding="utf-8") == "{broken"
    assert engine._read_only is True


def test_merged_abstract_history_is_not_a_single_new_attempt(tmp_path):
    engine = MetaEvolutionEngine(tmp_path)
    merged = _history((1, 8))[0]
    merged["_is_abstract"] = True
    merged["_merged_from"] = 8

    engine.analyze_and_optimize([merged], {})
    engine.analyze_and_optimize([merged], {})

    assert engine.get_strategy_scores() == {}


def test_upgrade_memory_persists_real_validation_result(tmp_path):
    memory = UpgradeMemory(tmp_path)
    memory.record({
        "applied_count": 1,
        "rejected_count": 0,
        "run_detection": {"success": False, "error": "tests failed"},
    })

    stored = memory.recent(1)[0]
    assert stored["run_detection"]["success"] is False
    assert stored["run_detection"]["error"] == "tests failed"
