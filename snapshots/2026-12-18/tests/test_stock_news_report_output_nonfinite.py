"""GI-20261217-014208: Excel 报告中非有限影响分的隔离——NaN 均值不得伪装「新闻中性」。"""

from __future__ import annotations

import math

from openpyxl import Workbook

from core.stock_news_report_output_mixin import StockNewsReportOutputMixin


class _Report(StockNewsReportOutputMixin):
    """最小测试载体：仅补齐 _write_comparison_sheet/_write_news_sheet 依赖的 _style_table。"""

    def _style_table(self, ws, header_color: str) -> None:
        return None


def _row(**overrides):
    row = {"ticker": "600519.SH", "company": "贵州茅台", "sector": "白酒", "title": "标题", "impact_score": 1.0}
    row.update(overrides)
    return row


def test_comparison_sheet_all_non_finite_scores_marked_missing_not_neutral():
    report = _Report()
    ws = Workbook().active
    signals = [_row(impact_score=float("nan")), _row(impact_score=float("inf"))]

    report._write_comparison_sheet(ws, signals, {})

    assert ws.cell(2, 5).value is None  # 平均影响分留空，不得写 NaN
    assert ws.cell(2, 9).value == "影响分缺失"


def test_comparison_sheet_average_uses_only_finite_scores():
    report = _Report()
    ws = Workbook().active
    signals = [
        _row(impact_score=2.0),
        _row(impact_score=float("nan")),
        _row(impact_score=None),
        _row(impact_score=float("inf")),
        _row(impact_score="bad"),
    ]

    report._write_comparison_sheet(ws, signals, {})

    assert ws.cell(2, 5).value == 2.0  # 仅按有效分求均值，不摊薄为 2/5
    assert ws.cell(2, 9).value == "新闻偏正向"


def test_comparison_sheet_zero_score_still_judged_neutral():
    report = _Report()
    ws = Workbook().active

    report._write_comparison_sheet(ws, [_row(impact_score=0.0)], {})

    assert ws.cell(2, 5).value == 0.0
    assert ws.cell(2, 9).value == "新闻中性"


def test_comparison_sheet_negative_average_still_judged_negative():
    report = _Report()
    ws = Workbook().active

    report._write_comparison_sheet(ws, [_row(impact_score=-1.5)], {})

    assert ws.cell(2, 5).value == -1.5
    assert ws.cell(2, 9).value == "新闻偏负向"


def test_news_sheet_non_finite_impact_score_written_blank():
    report = _Report()
    ws = Workbook().active
    signals = [
        _row(impact_score=float("nan")),
        _row(impact_score=float("inf")),
        _row(impact_score=1.5),
    ]

    report._write_news_sheet(ws, signals)

    assert ws.cell(2, 9).value is None
    assert ws.cell(3, 9).value is None
    assert ws.cell(4, 9).value == 1.5
    for row in (2, 3, 4):
        value = ws.cell(row, 9).value
        assert not (isinstance(value, float) and math.isnan(value))
