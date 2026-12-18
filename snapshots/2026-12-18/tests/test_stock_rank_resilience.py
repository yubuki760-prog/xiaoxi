"""股票排名韧性回归（GI-20261217-014207-7f461a / GI-20261217-014428-8a4b03）。

- rank_all_a_share_candidates 真实入口须跳过 None/非映射原始行，不得整批 AttributeError 崩溃；
- _write_gui_data_json 导出的 GUI JSON 对 NaN/Inf 等非有限浮点必须产出严格合法 JSON。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.stock_all_a_rank_detail_mixin import StockAllARankDetailMixin
from core.stock_news_learning import StockNewsLearningSession
from core.stock_news_report_output_mixin import StockNewsReportOutputMixin


def _strict_load(text: str) -> Any:
    """严格解析 JSON：NaN/Infinity/-Infinity 常量一律拒绝。"""

    def _reject(constant: str) -> Any:
        message = f"非法 JSON 常量: {constant}"
        raise ValueError(message)

    return json.loads(text, parse_constant=_reject)


class _RankStub(StockAllARankDetailMixin):
    """最小评分钩子替身（与 probe_stock_resilience 一致），真实入口挂 StockNewsLearningSession 调用。"""

    _sector_analyzer = None

    def _safe_float_or_zero(self, value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def _is_real_a_share_snapshot_row(self, row: Any) -> bool:
        return isinstance(row, dict) and bool(row.get("ticker"))

    def _extended_scoring_factors(self, raw: Any, news_sector_scores: Any, technical: Any) -> list[dict[str, Any]]:
        return [
            {"key": "momentum", "value": 1.0},
            {"key": "volatility", "value": 0.5},
            {"key": "liquidity", "value": 0.5},
            {"key": "extreme_risk", "value": 0.0},
        ]

    def _future_prediction_profile(self, raw: Any, factor_rows: Any, technical: Any) -> dict[str, Any]:
        return {
            "short_term_score_3d": 70.0,
            "medium_term_score_7d": 60.0,
            "long_term_score_15d": 50.0,
            "future_instability_score": 10.0,
            "prediction_confidence": 0.5,
        }

    def _remember_stock_scoring_formula(self, *args: Any, **kwargs: Any) -> None:
        return None


class _GuiStub(StockNewsReportOutputMixin):
    """报告输出最小替身：复用真实 _GUI_COLUMNS 与真实安全写盘。"""

    def __init__(self) -> None:
        self._GUI_COLUMNS = StockNewsLearningSession._GUI_COLUMNS


class TestRankAllAShareResilience:
    def test_non_mapping_rows_are_skipped_not_crashed(self) -> None:
        stub = _RankStub()
        rows: list[Any] = [
            None,
            "bad",
            42,
            {"ticker": "600519.SH", "company": "贵州茅台", "sector": "白酒", "pct_chg": 1.2, "latest_close": 1500.0},
        ]
        ranked = StockNewsLearningSession.rank_all_a_share_candidates(stub, rows)
        assert [item["ticker"] for item in ranked] == ["600519.SH"]
        assert ranked[0]["rank"] == 1

    def test_all_invalid_rows_yield_empty_ranking(self) -> None:
        stub = _RankStub()
        assert not StockNewsLearningSession.rank_all_a_share_candidates(stub, [])
        assert not StockNewsLearningSession.rank_all_a_share_candidates(stub, [None])
        assert not StockNewsLearningSession.rank_all_a_share_candidates(stub, ["bad", 7])


def _nan_ranking_rows() -> list[dict[str, Any]]:
    """含 NaN/-Inf/Inf 的排行行样本 + 一条干净对照行。"""
    return [
        {
            "rank": 1,
            "ticker": "600519.SH",
            "company": "贵州茅台",
            "sector": "白酒",
            "pct_chg": float("nan"),
            "latest_close": float("-inf"),
            "reference_score": float("inf"),
            "short_term_score_3d": 88.5,
        },
        {
            "rank": 2,
            "ticker": "000858.SZ",
            "company": "五粮液",
            "sector": "白酒",
            "pct_chg": 1.2,
        },
    ]


def _gui_payload_of(files: list[Path]) -> Any:
    payloads = [_strict_load(f.read_text(encoding="utf-8")) for f in files]
    return next(p for p in payloads if isinstance(p, dict) and "data" in p)


class TestGuiJsonExportResilience:
    def test_nonfinite_values_export_strict_json(self, tmp_path: Path) -> None:
        stub = _GuiStub()
        stub._write_gui_data_json(tmp_path / "ranking.json", _nan_ranking_rows(), "run-1")
        files = sorted(tmp_path.rglob("*gui_data*.json"))
        assert files, "GUI 数据文件未写出"
        data = _gui_payload_of(files)["data"]
        # NaN/-Inf/Inf 一律清洗为 None，有限值原样保留
        assert (data[0]["pct_chg"], data[0]["latest_close"], data[0]["reference_score"]) == (None, None, None)
        assert (data[0]["short_term_score_3d"], data[1]["pct_chg"]) == (88.5, 1.2)
