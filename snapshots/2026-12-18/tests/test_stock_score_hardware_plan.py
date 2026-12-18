"""全 A 评分阶段消费硬件计划：批间散热、遥测与原批次参数兼容。"""

import json


def _bare_scan_session(tmp_path):
    from core.stock_news_learning import StockNewsLearningSession

    session = object.__new__(StockNewsLearningSession)
    session.base_dir = tmp_path
    session._output_base = tmp_path
    session._raats_score_one = lambda raw, _t, _s: {
        "ticker": raw["ticker"], "reference_score": 1.0,
    }
    return session


def test_cpu_score_batches_consume_hardware_cooling_and_telemetry(tmp_path, monkeypatch):
    session = _bare_scan_session(tmp_path)
    sleeps = []
    monkeypatch.setattr("core.stock_all_a_scan_mixin.time.sleep", sleeps.append)
    batches = [[{"ticker": "600000.SH"}], [{"ticker": "000001.SZ"}]]

    scored = session._raats_score_batches(
        batches, {}, {}, False, None, "run-cpu", 2, 2,
        hardware_plan={"cooling_seconds_between_batches": 0.35},
    )

    assert len(scored) == 2 and sleeps == [0.35]
    history = tmp_path / "data" / "runtime" / "thermal_history.jsonl"
    records = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines()]
    assert [item["stage"] for item in records] == ["cpu_reference_score"] * 2
    assert [item["cooling_seconds"] for item in records] == [0.35, 0.0]


def test_cpu_score_batches_keep_legacy_no_plan_behavior(tmp_path, monkeypatch):
    session = _bare_scan_session(tmp_path)
    sleeps = []
    monkeypatch.setattr("core.stock_all_a_scan_mixin.time.sleep", sleeps.append)

    session._raats_score_batches(
        [[{"ticker": "600000.SH"}]], {}, {}, False, None, "run-cpu", 1, 1,
    )

    assert sleeps == []
    assert not (tmp_path / "data" / "runtime" / "thermal_history.jsonl").exists()


def test_full_scan_passes_plan_without_overriding_explicit_batch_size(tmp_path, monkeypatch):
    from core import stock_news_learning as module

    session = _bare_scan_session(tmp_path)
    session.fetcher = object()
    row = {"ticker": "600000.SH"}
    plan = {"cooling_seconds_between_batches": 0.2}
    seen = {}

    class _Prediction:
        def __init__(self, _base):
            pass

        def evaluate_due_predictions(self, _fetcher):
            return {}

    def prepare_batches(_snapshot, batch_size):
        seen["batch_size"] = batch_size
        return {}, [row], [[row]], 1

    def score_batches(*_args, **kwargs):
        seen["plan"] = kwargs["hardware_plan"]
        return [row]

    monkeypatch.setattr(module, "StockPredictionLearningTracker", _Prediction)
    stubs = {
        "_raats_prepare_run": lambda _top: (0.0, False, 1, "run-cpu"),
        "_raats_plan_hardware": lambda _top, _full: ({}, plan),
        "_raats_fetch_news": lambda _limit: [],
        "extract_stock_signals": lambda _news: [],
        "_news_sector_scores": lambda _signals, _news: {},
        "_raats_fetch_snapshot": lambda _full, _top: [row],
        "_raats_build_data_source_status": lambda _snapshot: {},
        "_raats_prepare_valid_batches": prepare_batches,
        "_raats_inject_index_pct": lambda snapshot, _valid: snapshot,
        "_raats_init_batch_store": lambda *_args: (None, False),
        "_remember_stock_scoring_formula": lambda: None,
        "_raats_build_stock_news_map": lambda _news: {},
        "_raats_inject_stock_news": lambda *_args: None,
        "_raats_score_batches": score_batches,
        "_raats_apply_filters_and_rank": lambda ranked, *_args: (ranked, [], 1),
        "_raats_attach_and_record": lambda ranking, *_args: (ranking, {}, {}),
        "_raats_finalize_and_report": lambda *_args: {"success": True},
    }
    for name, replacement in stubs.items():
        monkeypatch.setattr(session, name, replacement)

    result = session.run_all_a_share_trend_scan(
        tmp_path / "report.html", top_n=1, batch_size=37,
    )

    assert result["success"] is True
    assert seen["plan"] is plan
    assert seen["batch_size"] == 37
