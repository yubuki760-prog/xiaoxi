"""真未绑定路径回归：StockNewsLearningSession._raats_run_llm_learning（R3 子批 3.1）。

缺陷（改前可复现，见 test_output/_r3_red_proof_unbound.py 同族取证）：
    prediction_tracker.load_history() 抛异常时，completed_history 从未绑定，
    except 分支走完后 `return llm_insights, completed_history` 触发
    NameError: name 'completed_history' is not defined，
    真实异常（load_history 的故障）被二次 NameError 掩盖。
修复：try 前初始化 completed_history = []（守卫式，只加守卫不改正常路径）。
"""
from core.stock_news_learning import PublicMarketFetcher, StockNewsLearningSession


class _StubTracker:
    """load_history 必炸的预测追踪器桩。"""

    def load_history(self):
        raise RuntimeError("load_history boom")


class _StubSelf:
    """最小 self：只提供 _raats_run_llm_learning 用到的 _log。"""

    def __init__(self):
        self.logs = []

    def _log(self, level, msg):
        self.logs.append((level, msg))


def test_llm_learning_load_history_failure_returns_gracefully():
    stub = _StubSelf()
    insights, completed = StockNewsLearningSession._raats_run_llm_learning(
        stub, _StubTracker(), [], "run-1", {}
    )
    # 异常被降级记录进 llm_error，不再以 NameError 二次引爆
    assert "load_history boom" in str(insights.get("llm_error"))
    assert completed == []
    # 真实异常已留日志痕（不静默装成功）
    assert any("LLM学习引擎异常" in msg for _, msg in stub.logs)


def test_default_market_fetcher_uses_explicit_connection_pool():
    fetcher = PublicMarketFetcher(max_feed_attempts=1)

    assert fetcher.session is not None
    assert "http://" in fetcher.session.adapters
    assert "https://" in fetcher.session.adapters
