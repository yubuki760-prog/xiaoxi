"""A股标准 ticker → 行情商代码映射的兼容性回归。"""

from core.stock_source_helpers import _market_codes, _tx_qq_codes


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
