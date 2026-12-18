"""ScanBatchStore 写入原子性回归。"""

import sqlite3

import pytest

from core.stock_scan_store import ScanBatchStore


@pytest.fixture
def store(tmp_path):
    instance = ScanBatchStore(tmp_path / "scan.db")
    yield instance
    instance.close()


def _block_ticker(store, table, ticker):
    store._get_conn().execute(
        f"CREATE TRIGGER reject_{table} BEFORE INSERT ON {table} "
        f"WHEN NEW.ticker = '{ticker}' BEGIN SELECT RAISE(ABORT, 'blocked'); END"
    )


def test_save_klines_failure_keeps_previous_rows(store):
    store.save_klines("run", "600000", [{"close": 10}])
    _block_ticker(store, "batch_klines", "600000")

    with pytest.raises(sqlite3.IntegrityError, match="blocked"):
        store.save_klines("run", "600000", [{"close": 11}])

    assert store.get_klines("run", "600000") == [{"close": 10}]
    store._get_conn().execute("DROP TRIGGER reject_batch_klines")
    assert store.save_klines("run", "600000", [{"close": 12}]) == 1
    assert store.get_klines("run", "600000") == [{"close": 12}]


def test_save_batch_failure_keeps_previous_rows(store):
    store.save_batch("run", 0, [{"ticker": "600000", "reference_score": 10}])
    _block_ticker(store, "scan_batches", "600000")

    with pytest.raises(sqlite3.IntegrityError, match="blocked"):
        store.save_batch("run", 1, [{"ticker": "600000", "reference_score": 11}])

    rows = store.get_all_results("run")
    assert len(rows) == 1
    assert rows[0]["reference_score"] == 10


@pytest.mark.parametrize("score", ["bad", None, float("nan"), float("inf")])
def test_bad_reference_score_does_not_abort_batch(store, score):
    inserted = store.save_batch("run", 0, [
        {"ticker": "600000", "reference_score": score},
        {"ticker": "000001", "reference_score": 3},
    ])

    assert inserted == 2
    rows = {row["ticker"]: row for row in store.get_all_results("run")}
    assert rows["600000"]["reference_score"] == 0
    assert rows["000001"]["reference_score"] == 3


def test_non_mapping_scored_and_kline_rows_are_skipped(store):
    assert store.save_batch("run", 0, ["bad", None, {"ticker": "600000"}]) == 1
    assert store.save_klines("run", "600000", ["bad", None, {"close": 10}]) == 1
    assert [row["ticker"] for row in store.get_all_results("run")] == ["600000"]
    assert store.get_klines("run", "600000") == [{"close": 10}]


def test_non_mapping_json_rows_are_skipped_on_read(store):
    store.save_batch("run", 0, [{"ticker": "600000"}])
    store._get_conn().execute(
        "INSERT INTO scan_batches (run_id,batch_index,batch_size,total_batches,ticker,scored_data,reference_score) "
        "VALUES ('run',0,1,1,'bad-json','null',0)"
    )
    store._get_conn().commit()

    assert [row["ticker"] for row in store.get_top_n("run", 10)] == ["600000"]


def test_successful_save_replaces_only_same_ticker(store):
    assert store.save_klines("run", "600000", [{"close": 10}]) == 1
    assert store.save_klines("run", "000001", [{"close": 20}]) == 1
    assert store.save_klines("run", "600000", [{"close": 11}]) == 1
    assert store.get_klines("run", "600000") == [{"close": 11}]
    assert store.get_klines("run", "000001") == [{"close": 20}]
    assert store.save_klines("run", "600000", []) == 0
    assert store.get_klines("run", "600000") == []
    assert store.get_klines("run", "000001") == [{"close": 20}]
    assert store.save_batch("run", 0, [{"ticker": "600000", "reference_score": 10}]) == 1
    assert store.save_batch("run", 1, [{"ticker": "600000", "reference_score": 12}]) == 1
    assert store.get_all_results("run")[0]["reference_score"] == 12
