"""R3 可调用族回归：_log 动态绑定回退分支必须接受 level 关键字。

回归签名：plot_arc_generator / plot_flow_session 的 self._log 在回退分支
曾绑定 logging.Logger.info（签名不含 level），而调用方统一传 level=...，
回退路径运行时 TypeError。本文件锁死回退分支的可调用契约。
"""
from __future__ import annotations

import logging


class _StubChapterGen:
    """无 _log 属性的最小替身，触发回退分支。"""


def test_plot_arc_generator_fallback_log_accepts_level():
    from core.plot_arc_generator import PlotArcGenerator

    # 回退绑定 logger.info 时，只有 INFO 级别启用才会走到真实调用路径
    # （isEnabledFor 短路会掩盖 TypeError，必须先启用级别才可复现）。
    logging.getLogger("core.plot_arc_generator").setLevel(logging.INFO)
    gen = PlotArcGenerator(_StubChapterGen())
    # 回退分支必须接受 level=（回归：曾绑定 logger.info，level= 触发 TypeError）
    errors: list[BaseException] = []
    for lvl in ("WARN", "ERROR", "INFO"):
        try:
            gen._log("regression-probe", level=lvl)
        except TypeError as exc:  # noqa: PERF203
            errors.append(exc)
    assert not errors, f"回退 _log 必须接受 level= 关键字，实得 TypeError: {errors}"


def test_plot_arc_generator_primary_binding_keeps_level():
    from core.plot_arc_generator import PlotArcGenerator

    calls: list[tuple[str, str]] = []

    class _GenWithLog:
        def _log(self, msg: str, level: str = "INFO") -> None:
            calls.append((msg, level))

    gen = PlotArcGenerator(_GenWithLog())
    gen._log("probe", level="WARN")
    assert calls == [("probe", "WARN")]


def test_plot_flow_session_fallback_log_accepts_level():
    from core.plot_flow_session import PlotFlowSession

    logging.getLogger("core.plot_flow_session").setLevel(logging.INFO)
    session = PlotFlowSession(
        chapter_gen=_StubChapterGen(),
        plot_arc_gen=_StubChapterGen(),  # 无 _log → 触发会话自身回退
        task_plan={},
        arcs=[],
        start_chapter=1,
        end_chapter=1,
    )
    errors: list[BaseException] = []
    try:
        session._log("regression-probe", level="WARN")
    except TypeError as exc:
        errors.append(exc)
    assert not errors, f"回退 _log 必须接受 level= 关键字，实得 TypeError: {errors}"


def test_scan_with_quality_check_passes_tickers(monkeypatch):
    """回归：scan_with_quality_check 曾漏传 tickers 必需参数（运行时 TypeError）。"""
    import core.stock_news_learning as snl

    class _StubFetcher:
        def __init__(self):
            self.trend_tickers = None
            self.price_tickers = None

        def fetch_news(self, limit=50):
            return [{"title": "stub"}]

        def fetch_week_trends(self, tickers):
            self.trend_tickers = list(tickers)
            return {}

        def fetch_prices(self, tickers):
            self.price_tickers = list(tickers)
            return {}

    stub = _StubFetcher()

    class _StubSession:
        def __init__(self, base_dir=None):
            pass

        def extract_stock_signals(self, news):
            return [{"ticker": "sh600000"}, {"ticker": "sz000001"}]

        def build_reference_recommendations(self, signals, trends, prices, top_n=20):
            return []

    monkeypatch.setattr(snl, "PublicMarketFetcher", lambda: stub)
    monkeypatch.setattr(snl, "StockNewsLearningSession", _StubSession)
    result = snl.scan_with_quality_check()
    assert stub.trend_tickers == ["sh600000", "sz000001"]
    assert stub.price_tickers == ["sh600000", "sz000001"]
    assert "recommendations" in result


def test_ai_self_upgrade_log_callback_none_no_crash():
    """R3 真缺陷（keep-None 直呼崩溃面，safe_exceptions.py L193 实证）：
    ai_self_upgrade_engine 多处 except 分支直呼 self.log_callback(...)，
    回调缺省 None 时 TypeError 反而吞掉真实异常。修复后走 safe_log 收口。"""
    import tempfile
    from pathlib import Path

    from core.ai_self_upgrade_engine import AISelfUpgradeEngine

    engine = object.__new__(AISelfUpgradeEngine)
    engine.log_callback = None  # keep-None 契约：回调缺省为 None
    with tempfile.TemporaryDirectory() as td:
        blocker = Path(td) / "blocker"
        blocker.write_text("x", encoding="utf-8")  # 文件占位，子路径写入必失败
        engine._prompt_template_dir = blocker / "sub"
        out = engine._load_prompt_template("t", "DEFAULT_TEXT")
    assert out == "DEFAULT_TEXT"  # 写模板失败路径不再被 None 回调 TypeError 吞掉
