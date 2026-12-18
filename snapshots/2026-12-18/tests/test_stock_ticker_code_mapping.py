"""A股标准 ticker → 行情商代码映射的兼容性回归。"""

from core.stock_source_helpers import _market_codes, _tx_qq_codes
from core.stock_source_parsers import _em_snapshot_row, eastmoney_ticker


def test_market_codes_preserve_prefixes_and_skip_unknown():
    codes, mapping = _market_codes(
        ["600000.SH", "000001.sz", "430047.BJ", "AAPL", None]
    )

    assert codes == ["sh600000", "sz000001", "bj430047"]
    assert mapping == {
        "sh600000": "600000.SH",
        "sz000001": "000001.sz",
        "bj430047": "430047.BJ",
    }


def test_tencent_mapping_delegates_same_contract():
    assert _tx_qq_codes(["600519.SH"]) == (
        ["sh600519"],
        {"sh600519": "600519.SH"},
    )


def test_market_codes_reject_malformed_numeric_codes():
    for ticker in ("abc.SH", "60051.SH", "6005190.SZ", "600519", "600519.HK"):
        assert _market_codes([ticker]) == ([], {})


def _em_row(code, market="1", latest=10.0, pct=1.2):
    return {"f12": code, "f13": market, "f14": "样本", "f2": latest, "f3": pct}


def test_eastmoney_snapshot_requires_six_digit_code_and_valid_price():
    assert _em_snapshot_row(_em_row("600519"), "em")["ticker"] == "600519.SH"
    assert eastmoney_ticker({"f12": "430047", "f13": "0"}) == "430047.BJ"
    for code in ("", "60051", "6005190", "abc", "None"):
        assert eastmoney_ticker({"f12": code, "f13": "1"}) == ""
        assert _em_snapshot_row(_em_row(code), "em") is None
    assert _em_snapshot_row(_em_row("600519", latest=None), "em") is None
    assert _em_snapshot_row(_em_row("600519", pct=None), "em") is None
