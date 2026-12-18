"""硬件编排的有序回收、CPU 配额与抓取遥测接线回归。"""

import time

from core.hardware_orchestrator import HardwareOrchestrator
from core.public_market_fetcher import PublicMarketFetcher


def test_batch_results_follow_input_order_not_completion_order():
    orch = HardwareOrchestrator()

    def worker(item):
        time.sleep(0.03 if item == "first" else 0.001)
        return item

    results = orch.run_in_batches(
        ["first", "second", "third"],
        worker,
        max_workers=3,
        batch_size=3,
        cooling_seconds=0,
    )

    assert results == ["first", "second", "third"]


def test_cpu_score_workers_never_exceed_logical_cpu():
    assert HardwareOrchestrator(logical_cpu_count=1).plan_scan_workload()["cpu_score_workers"] == 1
    assert HardwareOrchestrator(logical_cpu_count=2).plan_scan_workload()["cpu_score_workers"] == 2


def test_public_market_fetcher_uses_project_root_for_telemetry(tmp_path, monkeypatch):
    fetcher = PublicMarketFetcher(project_root=tmp_path)
    monkeypatch.setattr(fetcher, "_fetch_tencent_klines", lambda *_a, **_k: [])
    monkeypatch.setattr(fetcher, "_fetch_sina_klines", lambda *_a, **_k: [])

    fetcher.fetch_recent_klines(["600000.SH"])

    history = tmp_path / "data" / "runtime" / "thermal_history.jsonl"
    assert history.exists()
    assert '"stage": "kline"' in history.read_text(encoding="utf-8")


def test_external_fetcher_receives_session_project_root(tmp_path):
    from core.stock_news_learning import StockNewsLearningSession

    fetcher = PublicMarketFetcher(project_root=None)
    StockNewsLearningSession(tmp_path, fetcher=fetcher)
    assert fetcher.project_root == tmp_path


def test_fetcher_telemetry_follows_output_directory_fallback(tmp_path, monkeypatch):
    from pathlib import Path

    from core.stock_news_learning import StockNewsLearningSession

    blocked = tmp_path / "not_a_directory"
    blocked.write_text("occupied", encoding="utf-8")
    home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    fetcher = PublicMarketFetcher(project_root=None)

    session = StockNewsLearningSession(blocked, fetcher=fetcher)

    assert fetcher.project_root == session._output_base
    assert fetcher.project_root == home / "Documents" / "筱溪报告"


def test_scan_with_quality_check_uses_base_dir_before_fetch(monkeypatch, tmp_path):
    from core import stock_news_learning

    created = []

    class FakeFetcher:
        def __init__(self, project_root=None):
            self.project_root = project_root
            created.append(self)

        def fetch_news(self):
            return []

        def fetch_week_trends(self, _tickers):
            return {}

        def fetch_prices(self, _tickers):
            return {}

    class FakeSession:
        def __init__(self, base_dir, fetcher=None):
            self.base_dir = base_dir
            self.fetcher = fetcher

        def extract_stock_signals(self, _news):
            return []

        def build_reference_recommendations(self, *_args, **_kwargs):
            return []

    monkeypatch.setattr(stock_news_learning, "PublicMarketFetcher", FakeFetcher)
    monkeypatch.setattr(stock_news_learning, "StockNewsLearningSession", FakeSession)

    result = stock_news_learning.scan_with_quality_check(tmp_path)

    assert created[0].project_root == tmp_path
    assert result["recommendations"] == []
