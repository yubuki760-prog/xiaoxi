"""R4 复杂度债拆解 · core/stock_multi_source.py 行为快照测试。

为行为等价重构（radon cc>10 拆解）提供等价护栏：
全部用假会话 / 假 DataFrame 注入，零网络、零随机、断言为字面量快照。
重构前后运行结果必须逐字节一致。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.stock_multi_source import (  # noqa: E402
    AkshareBackend,
    BaoStockBackend,
    EastmoneyHTTPBackend,
    MultiSourceAggregator,
    NetEaseHTTPBackend,
    SinaHTTPBackend,
    TencentHTTPBackend,
    TushareBackend,
)


class _FakeResp:
    def __init__(self, *, text="", json_data=None, status_code=200):
        self.text = text
        self._json = json_data
        self.status_code = status_code
        self.encoding = "utf-8"

    def raise_for_status(self):
        return None

    def json(self):
        return self._json


class _FakeSession:
    def __init__(self, resp):
        self._resp = resp

    def get(self, url, timeout=None, headers=None):
        return self._resp


def _em_backend(resp) -> EastmoneyHTTPBackend:
    backend = EastmoneyHTTPBackend.__new__(EastmoneyHTTPBackend)
    backend.timeout = 8
    backend.session = _FakeSession(resp)
    backend._available = None
    return backend


# ---------------------------------------------------------------------------
# EastmoneyHTTPBackend.get_snapshot
# ---------------------------------------------------------------------------

_EM_SNAPSHOT_PAYLOAD = {
    "data": {
        "diff": [
            {
                "f12": "600519", "f13": 1, "f14": "贵州茅台",
                "f2": 1800.5, "f3": 1.23, "f4": 21.5, "f5": 12345,
                "f6": 230000000.0, "f7": 1.5, "f8": 0.42, "f10": 1.1,
                "f15": 1810.0, "f16": 1780.0, "f17": 1790.0, "f18": 1778.0,
                "f20": 2260000000000.0, "f21": 2260000000000.0, "f23": 8.5,
            },
            {
                "f12": "000001", "f13": 0, "f14": "平安银行",
                "f2": 10.5, "f3": -0.5, "f4": -0.05, "f5": None,
                "f6": 0, "f7": None, "f8": 0.3, "f10": None,
                "f15": None, "f16": 10.1, "f17": 10.4, "f18": 10.55,
                "f20": 0, "f21": 200000000000.0, "f23": None,
            },
            {
                "f12": "830799", "f13": 0, "f14": "艾融软件",
                "f2": 12.0, "f3": 3.0, "f4": 0.35,
            },
            {
                "f12": "999999", "f13": 0, "f14": "缺价股",
                "f2": None, "f3": 1.0,
            },
            {
                "f12": "430047", "f13": 0, "f14": "零涨幅",
                "f2": 5.0, "f3": 0.0,
            },
        ]
    }
}


def test_em_get_snapshot_row_mapping():
    backend = _em_backend(_FakeResp(json_data=_EM_SNAPSHOT_PAYLOAD))
    result = backend.get_snapshot(["600519.SH", "000001.SZ", "830799.BJ", "BAD"])

    assert list(result.keys()) == ["600519.SH", "000001.SZ", "830799.BJ", "430047.BJ"]
    assert result["600519.SH"] == {
        "ticker": "600519.SH",
        "company": "贵州茅台",
        "sector": "",
        "latest_close": 1800.5,
        "pct_chg": 1.23,
        "chg": 21.5,
        "volume": 12345.0,
        "amount": 230000000.0,
        "amplitude": 1.5,
        "turnover": 0.42,
        "volume_ratio": 1.1,
        "high": 1810.0,
        "low": 1780.0,
        "open": 1790.0,
        "previous_close": 1778.0,
        "market_cap": 2260000000000.0,
        "float_market_cap": 2260000000000.0,
        "pb": 8.5,
        "data_source": "eastmoney_http",
    }
    # None/0 字段回落默认值：volume/amplitude/volume_ratio/market_cap/pb -> 0.0，
    # high/low/open/previous_close -> latest_close
    assert result["000001.SZ"] == {
        "ticker": "000001.SZ",
        "company": "平安银行",
        "sector": "",
        "latest_close": 10.5,
        "pct_chg": -0.5,
        "chg": -0.05,
        "volume": 0.0,
        "amount": 0.0,
        "amplitude": 0.0,
        "turnover": 0.3,
        "volume_ratio": 0.0,
        "high": 10.5,
        "low": 10.1,
        "open": 10.4,
        "previous_close": 10.55,
        "market_cap": 0.0,
        "float_market_cap": 200000000000.0,
        "pb": 0.0,
        "data_source": "eastmoney_http",
    }
    # 代码 8/4/9 开头 → 北交所后缀 BJ；缺失字段全走默认
    bj = result["830799.BJ"]
    assert bj["ticker"] == "830799.BJ"
    assert bj["latest_close"] == 12.0
    assert bj["pct_chg"] == 3.0
    assert bj["chg"] == 0.35
    assert bj["high"] == 12.0 and bj["low"] == 12.0
    assert bj["open"] == 12.0 and bj["previous_close"] == 12.0
    # pct 为 0.0 不算缺价（仅 None 跳过）
    zero_pct = result["430047.BJ"]
    assert zero_pct["pct_chg"] == 0.0
    assert zero_pct["latest_close"] == 5.0


def test_em_get_snapshot_no_secid_returns_empty():
    backend = _em_backend(_FakeResp(json_data=_EM_SNAPSHOT_PAYLOAD))
    assert backend.get_snapshot(["BAD", "600519"]) == {}


# ---------------------------------------------------------------------------
# EastmoneyHTTPBackend.get_klines
# ---------------------------------------------------------------------------

_EM_KLINE_PAYLOAD = {
    "data": {
        "klines": [
            "2026-01-02,1790.0,1800.5,1810.0,1780.0,12345",
            "2026-01-03,bad",
            "2026-01-04,11,x,12,10,2000",
            "2026-01-05,,11.5,, ,3000",
        ]
    }
}


def test_em_get_klines_row_mapping():
    backend = _em_backend(_FakeResp(json_data=_EM_KLINE_PAYLOAD))
    rows = backend.get_klines("600519.SH", days=5)
    assert rows == [
        {
            "date": "2026-01-02",
            "open": 1790.0,
            "close": 1800.5,
            "high": 1810.0,
            "low": 1780.0,
            "volume": 12345.0,
            "data_source": "eastmoney_http",
        },
        {
            "date": "2026-01-05",
            "open": 11.5,
            "close": 11.5,
            "high": 11.5,
            "low": 11.5,
            "volume": 3000.0,
            "data_source": "eastmoney_http",
        },
    ]


def test_em_get_klines_bad_ticker_returns_empty():
    backend = _em_backend(_FakeResp(json_data=_EM_KLINE_PAYLOAD))
    assert backend.get_klines("BAD.XX", days=5) == []


# ---------------------------------------------------------------------------
# EastmoneyHTTPBackend.get_news
# ---------------------------------------------------------------------------

_EM_NEWS_PAYLOAD = {
    "news": {
        "data": {
            "items": [
                {
                    "title": "新闻A",
                    "summary": "摘要A",
                    "uniqueUrl": "http://a",
                    "source": "上证报",
                    "showDateTime": "2026-11-30 09:00:00",
                },
                {"title": "   ", "summary": "无标题", "uniqueUrl": "http://x"},
                {"title": "新闻B", "digest": "摘要B", "url": "http://b", "publishDate": "2026-11-29"},
            ]
        }
    },
    "notice": {"data": {"items": [{"title": "公告C", "uniqueUrl": "http://c"}, {"title": "公告D", "uniqueUrl": "http://d"}]}},
    "meta": "string-ignored",
}


def test_em_get_news_row_mapping():
    backend = _em_backend(_FakeResp(json_data=_EM_NEWS_PAYLOAD))
    items = backend.get_news("600519.SH", limit=3)
    assert items == [
        {
            "title": "新闻A",
            "summary": "摘要A",
            "source": "上证报",
            "url": "http://a",
            "published": "2026-11-30 09:00:00",
            "query_ticker": "600519.SH",
            "data_source": "eastmoney_http",
        },
        {
            "title": "新闻B",
            "summary": "摘要B",
            "source": "东方财富F10",
            "url": "http://b",
            "published": "2026-11-29",
            "query_ticker": "600519.SH",
            "data_source": "eastmoney_http",
        },
        {
            "title": "公告C",
            "summary": "",
            "source": "东方财富F10",
            "url": "http://c",
            "published": "",
            "query_ticker": "600519.SH",
            "data_source": "eastmoney_http",
        },
    ]


def test_em_get_news_unsupported_suffix_returns_empty():
    backend = _em_backend(_FakeResp(json_data=_EM_NEWS_PAYLOAD))
    assert backend.get_news("BAD", limit=3) == []


# ---------------------------------------------------------------------------
# AkshareBackend / TushareBackend 假 DataFrame 与假库
# ---------------------------------------------------------------------------

class _FakeDF:
    def __init__(self, rows, columns):
        self._rows = list(rows)
        self.columns = list(columns)

    @property
    def empty(self):
        return not self._rows

    def iterrows(self):
        return iter(enumerate(self._rows))

    def head(self, n):
        return _FakeDF(self._rows[:n], self.columns)

    def tail(self, n):
        return _FakeDF(self._rows[-n:], self.columns)

    @property
    def iloc(self):
        return self._rows


class _FakeAk:
    def __init__(self, spot=None, hist=None, news=None):
        self._spot = spot
        self._hist = hist
        self._news = news

    def stock_zh_a_spot_em(self):
        return self._spot

    def stock_zh_a_hist(self, **kwargs):
        return self._hist

    def stock_news_em(self, **kwargs):
        return self._news


class _FakePro:
    def __init__(self, cal=None, daily_snap=None, basic=None, daily_klines=None, news=None):
        self._cal = cal
        self._daily_snap = daily_snap
        self._basic = basic
        self._daily_klines = daily_klines
        self._news = news

    def trade_cal(self, **kwargs):
        return self._cal

    def daily(self, **kwargs):
        if "trade_date" in kwargs:
            return self._daily_snap
        return self._daily_klines

    def daily_basic(self, **kwargs):
        return self._basic

    def news(self, **kwargs):
        return self._news


def _ak_backend(ak) -> AkshareBackend:
    backend = AkshareBackend.__new__(AkshareBackend)
    backend.timeout = 8
    backend._available = True
    backend._ak = ak
    return backend


def _ts_backend(pro) -> TushareBackend:
    backend = TushareBackend.__new__(TushareBackend)
    backend.timeout = 8
    backend._available = True
    backend._ts = None
    backend._pro = pro
    return backend


# ---------------------------------------------------------------------------
# AkshareBackend
# ---------------------------------------------------------------------------

_AK_SPOT = _FakeDF(
    [
        {
            "代码": "600519", "名称": "贵州茅台",
            "最新价": "1700.5", "涨跌幅": "1.2", "涨跌额": "20.1",
            "成交量": "12345", "成交额": "23000000.0", "振幅": "1.5",
            "换手率": "0.42", "量比": "1.1", "最高": "1710.0",
            "最低": "1690.0", "今开": "1695.0", "昨收": "1680.4",
            "总市值": "2260000000000.0", "流通市值": "2260000000000.0", "市净率": "8.5",
        },
        {"代码": "000002", "名称": "万科A", "最新价": "10.5", "涨跌幅": "-0.5"},
        {"代码": "300750", "名称": "宁德时代", "最新价": None, "涨跌幅": "1.0"},
    ],
    ["代码", "名称", "最新价", "涨跌幅"],
)


def test_ak_get_snapshot_row_mapping():
    backend = _ak_backend(_FakeAk(spot=_AK_SPOT))
    result = backend.get_snapshot(["600519.SH", "300750.SZ"])
    assert list(result.keys()) == ["600519.SH"]
    assert result["600519.SH"] == {
        "ticker": "600519.SH",
        "company": "贵州茅台",
        "sector": "",
        "latest_close": 1700.5,
        "pct_chg": 1.2,
        "chg": 20.1,
        "volume": 12345.0,
        "amount": 23000000.0,
        "amplitude": 1.5,
        "turnover": 0.42,
        "volume_ratio": 1.1,
        "high": 1710.0,
        "low": 1690.0,
        "open": 1695.0,
        "previous_close": 1680.4,
        "market_cap": 2260000000000.0,
        "float_market_cap": 2260000000000.0,
        "pb": 8.5,
        "data_source": "akshare",
    }


def test_ak_get_klines_row_mapping():
    hist = _FakeDF(
        [
            {"日期": "2026-01-02", "开盘": "1790.0", "收盘": "1800.5",
             "最高": "1810.0", "最低": "1780.0", "成交量": "12345"},
            {"日期": "2026-01-03", "开盘": "11", "收盘": None},
            {"日期": "2026-01-04", "开盘": "", "收盘": "11.5",
             "最高": "", "最低": "", "成交量": ""},
        ],
        ["日期", "开盘", "收盘", "最高", "最低", "成交量"],
    )
    backend = _ak_backend(_FakeAk(hist=hist))
    rows = backend.get_klines("600519.SH", days=5)
    assert rows == [
        {"date": "2026-01-02", "open": 1790.0, "close": 1800.5,
         "high": 1810.0, "low": 1780.0, "volume": 12345.0, "data_source": "akshare"},
        {"date": "2026-01-04", "open": 11.5, "close": 11.5,
         "high": 11.5, "low": 11.5, "volume": 0.0, "data_source": "akshare"},
    ]


def test_ak_get_news_row_mapping():
    news = _FakeDF(
        [
            {"发布时间": "2026-11-30 09:00", "新闻标题": "新闻A",
             "新闻内容": "内容A", "文章来源": "上证报"},
            {"发布时间": "2026-11-29", "新闻标题": "  ",
             "新闻内容": "无标题", "文章来源": "x"},
            {"发布时间": "2026-11-28", "新闻标题": "新闻B",
             "新闻内容": "内容B", "文章来源": ""},
        ],
        ["发布时间", "新闻标题", "新闻内容", "文章来源"],
    )
    backend = _ak_backend(_FakeAk(news=news))
    items = backend.get_news("600519.SH", limit=3)
    assert items == [
        {"title": "新闻A", "summary": "内容A", "source": "上证报", "url": "",
         "published": "2026-11-30 09:00", "query_ticker": "600519.SH",
         "data_source": "akshare"},
        {"title": "新闻B", "summary": "内容B", "source": "akshare", "url": "",
         "published": "2026-11-28", "query_ticker": "600519.SH",
         "data_source": "akshare"},
    ]


# ---------------------------------------------------------------------------
# TushareBackend
# ---------------------------------------------------------------------------

_TS_CAL = _FakeDF([{"cal_date": "20261130"}], ["cal_date"])

_TS_DAILY = _FakeDF(
    [
        {"ts_code": "600519.SH", "open": "1695.0", "high": "1710.0",
         "low": "1690.0", "close": "1700.5", "pre_close": "1680.4",
         "change": "20.1", "pct_chg": "1.2", "vol": "12345",
         "amount": "23000000.0"},
        {"ts_code": "000001.SZ", "open": "", "high": None, "low": None,
         "close": "10.5", "pre_close": "", "change": "", "pct_chg": "-0.5",
         "vol": None, "amount": None},
        {"ts_code": "BAD.SS", "close": None, "pct_chg": "1.0"},
    ],
    ["ts_code", "close", "pct_chg"],
)

_TS_BASIC = _FakeDF(
    [
        {"ts_code": "600519.SH", "turnover_rate": "0.42", "volume_ratio": "1.1",
         "pe": "30", "pb": "8.5", "total_mv": "2260000000000.0",
         "circ_mv": "2260000000000.0"},
        {"ts_code": "000001.SZ", "turnover_rate": "", "volume_ratio": "",
         "pb": None, "total_mv": None, "circ_mv": "200000000000.0"},
    ],
    ["ts_code", "turnover_rate", "volume_ratio", "pb", "total_mv", "circ_mv"],
)


def test_ts_get_snapshot_row_mapping():
    pro = _FakePro(cal=_TS_CAL, daily_snap=_TS_DAILY, basic=_TS_BASIC)
    backend = _ts_backend(pro)
    result = backend.get_snapshot(["600519.SH", "000001.SZ", "BAD.SS"])
    assert list(result.keys()) == ["600519.SH", "000001.SZ"]
    assert result["600519.SH"] == {
        "ticker": "600519.SH",
        "company": "",
        "sector": "",
        "latest_close": 1700.5,
        "pct_chg": 1.2,
        "chg": 20.1,
        "volume": 12345.0,
        "amount": 23000000.0,
        "amplitude": 0.0,
        "turnover": 0.42,
        "volume_ratio": 1.1,
        "high": 1710.0,
        "low": 1690.0,
        "open": 1695.0,
        "previous_close": 1680.4,
        "market_cap": 2260000000000.0,
        "float_market_cap": 2260000000000.0,
        "pb": 8.5,
        "data_source": "tushare",
    }
    # 空串/None 字段回落：chg/volume/amount/turnover/volume_ratio/market_cap/pb -> 0.0，
    # high/low/open/previous_close -> close
    assert result["000001.SZ"] == {
        "ticker": "000001.SZ",
        "company": "",
        "sector": "",
        "latest_close": 10.5,
        "pct_chg": -0.5,
        "chg": 0.0,
        "volume": 0.0,
        "amount": 0.0,
        "amplitude": 0.0,
        "turnover": 0.0,
        "volume_ratio": 0.0,
        "high": 10.5,
        "low": 10.5,
        "open": 10.5,
        "previous_close": 10.5,
        "market_cap": 0.0,
        "float_market_cap": 200000000000.0,
        "pb": 0.0,
        "data_source": "tushare",
    }


def test_ts_get_klines_row_mapping():
    klines = _FakeDF(
        [
            {"trade_date": "20260102", "open": "1790.0", "high": "1810.0",
             "low": "1780.0", "close": "1800.5", "vol": "12345"},
            {"trade_date": "20260103", "close": None},
        ],
        ["trade_date", "close"],
    )
    pro = _FakePro(daily_klines=klines)
    backend = _ts_backend(pro)
    rows = backend.get_klines("600519.SH", days=5)
    assert rows == [
        {"date": "20260102", "open": 1790.0, "close": 1800.5,
         "high": 1810.0, "low": 1780.0, "volume": 12345.0,
         "data_source": "tushare"},
    ]


def test_ts_get_news_row_mapping():
    news = _FakeDF(
        [
            {"title": "新闻A", "content": "贵州茅台600519发布年报",
             "url": "http://a", "datetime": "2026-11-30 09:00"},
            {"title": "无关新闻", "content": "别的公司事情",
             "url": "http://b", "datetime": "2026-11-29"},
            {"title": "", "content": "600519无标题新闻",
             "url": "http://c", "datetime": "2026-11-28"},
            {"title": "新闻D", "content": "600519又一新闻",
             "url": "http://d", "datetime": "2026-11-27"},
        ],
        ["title", "content", "url", "datetime"],
    )
    backend = _ts_backend(_FakePro(news=news))
    items = backend.get_news("600519.SH", limit=2)
    assert items == [
        {"title": "新闻A", "summary": "贵州茅台600519发布年报", "source": "tushare",
         "url": "http://a", "published": "2026-11-30 09:00",
         "query_ticker": "600519.SH", "data_source": "tushare"},
        {"title": "600519无标题新闻", "summary": "600519无标题新闻",
         "source": "tushare", "url": "http://c", "published": "2026-11-28",
         "query_ticker": "600519.SH", "data_source": "tushare"},
    ]


# ---------------------------------------------------------------------------
# 批3：SinaHTTPBackend.get_snapshot
# ---------------------------------------------------------------------------

def _sina_line(code: str, fields: list) -> str:
    return f'var hq_str_{code}="' + ",".join(str(f) for f in fields) + '";'


def _sina_backend(resp) -> SinaHTTPBackend:
    backend = SinaHTTPBackend.__new__(SinaHTTPBackend)
    backend.timeout = 8
    backend.session = _FakeSession(resp)
    backend._available = None
    return backend


_SINA_FIELDS_600519 = [
    "贵州茅台", "1695.0", "1680.4", "1700.5", "1710.0", "1690.0", "0", "0",
    "12345", "23000000.0",
] + ["0"] * 21 + ["20.1", "1.2"]

_SINA_FIELDS_000001 = [
    "平安银行", "", "", "10.5", "", "10.1", "0", "0", "", "",
] + ["0"] * 21 + ["-0.05", "-0.5"]

# 32 个字段但最新价为0：属于无效行情，即使可解析也必须跳过。
# 有效核心价格的截断行由 test_sina_snapshot_partial_fields.py 覆盖。
_SINA_FIELDS_32 = ["万科A"] + ["0"] * 31


def test_sina_get_snapshot_row_mapping():
    text = "\n".join([
        _sina_line("sh600519", _SINA_FIELDS_600519),
        _sina_line("sz000001", _SINA_FIELDS_000001),
        "no equals sign here",
    ])
    backend = _sina_backend(_FakeResp(text=text))
    result = backend.get_snapshot(["600519.SH", "000001.SZ", "BAD"])
    assert list(result.keys()) == ["600519.SH", "000001.SZ"]
    assert result["600519.SH"] == {
        "ticker": "600519.SH",
        "company": "贵州茅台",
        "sector": "",
        "latest_close": 1700.5,
        "pct_chg": 1.2,
        "chg": 20.1,
        "volume": 12345.0,
        "amount": 23000000.0,
        "high": 1710.0,
        "low": 1690.0,
        "open": 1695.0,
        "previous_close": 1680.4,
        "market_cap": 0.0,
        "float_market_cap": 0.0,
        "pb": 0.0,
        "volume_ratio": 0.0,
        "data_source": "sina_http",
    }
    assert result["000001.SZ"] == {
        "ticker": "000001.SZ",
        "company": "平安银行",
        "sector": "",
        "latest_close": 10.5,
        "pct_chg": -0.5,
        "chg": -0.05,
        "volume": 0.0,
        "amount": 0.0,
        "high": 10.5,
        "low": 10.1,
        "open": 10.5,
        "previous_close": 10.5,
        "market_cap": 0.0,
        "float_market_cap": 0.0,
        "pb": 0.0,
        "volume_ratio": 0.0,
        "data_source": "sina_http",
    }


def test_sina_get_snapshot_32_field_line_skipped():
    # 全零占位行不是有效行情；不能因缺少末尾涨跌幅字段而伪造快照。
    text = _sina_line("sz000002", _SINA_FIELDS_32)
    backend = _sina_backend(_FakeResp(text=text))
    assert backend.get_snapshot(["000002.SZ"]) == {}


# ---------------------------------------------------------------------------
# 批3：TencentHTTPBackend.get_snapshot
# ---------------------------------------------------------------------------

def _tx_line(prefix: str, code: str, fields: dict) -> str:
    vals = ["0"] * 50
    for idx, val in fields.items():
        vals[idx] = val
    return f'v_{prefix}{code}="' + "~".join(vals) + '";'


def _tx_backend(resp) -> TencentHTTPBackend:
    backend = TencentHTTPBackend.__new__(TencentHTTPBackend)
    backend.timeout = 8
    backend.session = _FakeSession(resp)
    backend._available = None
    return backend


def test_tencent_get_snapshot_row_mapping():
    text = "\n".join([
        _tx_line("sh", "600519", {
            0: "1", 1: "贵州茅台", 2: "600519", 3: "1700.5", 4: "1680.4",
            5: "1695.0", 6: "12345", 31: "20.1", 32: "1.2", 33: "1710.0",
            34: "1690.0", 37: "23000.0", 45: "2260000000000.0",
            46: "2260000000000.0", 47: "1.1", 48: "8.5",
        }),
        _tx_line("sz", "000001", {
            0: "1", 1: "平安银行", 2: "000001", 3: "10.5", 4: "", 5: "",
            6: "", 31: "-0.05", 32: "-0.5", 33: "", 34: "10.1", 37: "",
            45: "", 46: "", 47: "", 48: "",
        }),
    ])
    backend = _tx_backend(_FakeResp(text=text))
    result = backend.get_snapshot(["600519.SH", "000001.SZ"])
    assert list(result.keys()) == ["600519.SH", "000001.SZ"]
    assert result["600519.SH"] == {
        "ticker": "600519.SH",
        "company": "贵州茅台",
        "sector": "",
        "latest_close": 1700.5,
        "pct_chg": 1.2,
        "chg": 20.1,
        "volume": 1234500.0,
        "amount": 230000000.0,
        "high": 1710.0,
        "low": 1690.0,
        "open": 1695.0,
        "previous_close": 1680.4,
        "market_cap": 2260000000000.0,
        "float_market_cap": 2260000000000.0,
        "pb": 8.5,
        "volume_ratio": 1.1,
        "data_source": "tencent_http",
    }
    assert result["000001.SZ"] == {
        "ticker": "000001.SZ",
        "company": "平安银行",
        "sector": "",
        "latest_close": 10.5,
        "pct_chg": -0.5,
        "chg": -0.05,
        "volume": 0,
        "amount": 0,
        "high": 10.5,
        "low": 10.1,
        "open": 10.5,
        "previous_close": 10.5,
        "market_cap": 0.0,
        "float_market_cap": 0.0,
        "pb": 0.0,
        "volume_ratio": 0.0,
        "data_source": "tencent_http",
    }


def test_tencent_get_snapshot_edge_lines_skipped():
    text = "\n".join([
        'v_sh600000="1~x~600000"',  # 字段不足 49
        _tx_line("sh", "999999", {0: "1", 2: "999999", 3: "9.9"}),  # 代码不在 ticker_map
        _tx_line("sz", "000002", {0: "1", 2: "000002", 3: ""}),  # 最新价为空
        "",
        "no tilde line",
    ])
    backend = _tx_backend(_FakeResp(text=text))
    assert backend.get_snapshot(["600000.SH", "000002.SZ"]) == {}


def test_tencent_snapshot_rejects_non_positive_latest():
    for latest in ("0", "-1", "NaN"):
        text = _tx_line("sh", "600519", {1: "贵州茅台", 2: "600519", 3: latest})
        backend = _tx_backend(_FakeResp(text=text))
        assert backend.get_snapshot(["600519.SH"]) == {}


def test_tencent_kline_rejects_non_positive_close_and_bad_ticker():
    rows = [
        ["2026-12-15", "10.0", "10.5", "10.8", "9.9", "1000"],
        ["2026-12-16", "0", "0", "0", "0", "0"],
        ["2026-12-17", "-1", "-1", "-1", "-1", "0"],
    ]
    payload = {"data": {"sh600519": {"qfqday": rows}}}
    backend = _tx_backend(_FakeResp(json_data=payload))
    assert [row["close"] for row in backend.get_klines("600519.SH")] == [10.5]

    class _NoHttp:
        def get(self, *_args, **_kwargs):
            raise AssertionError("非法代码不得发请求")

    backend.session = _NoHttp()
    assert backend.get_klines("abc.SH") == []


# ---------------------------------------------------------------------------
# 批3：NetEaseHTTPBackend.get_klines
# ---------------------------------------------------------------------------

def _netease_backend(resp) -> NetEaseHTTPBackend:
    backend = NetEaseHTTPBackend.__new__(NetEaseHTTPBackend)
    backend.timeout = 8
    backend.session = _FakeSession(resp)
    backend._available = None
    return backend


def _csv_line(parts: list) -> str:
    return ",".join(str(p) for p in parts)


def test_netease_get_klines_row_mapping():
    row1 = ["2026-11-27", "1", "贵州茅台", "1700.5", "1710.0", "1690.0",
            "1695.0", "1680.4", "20.1", "1.2", "0.42", "12345", "23000000.0",
            "2260000000000"]
    row2 = ["2026-11-28", "1", "平安银行", "10.5", "", "10.1",
            "", "", "", "", "", "", "", ""]
    row_short = ["2026-11-29", "1", "2"]
    row_no_close = ["2026-11-30", "1", "万科A", "", "15.0", "14.0", "14.5",
                    "14.2", "0.8", "5", "1", "200", "3000", "4000"]
    text = "\n".join([
        _csv_line(["日期", "代码", "名称", "TCLOSE", "HIGH", "LOW", "TOPEN",
                   "LCLOSE", "CHG", "PCHG", "TURNOVER", "VOTURNOVER",
                   "VATURNOVER", "TCAP"]),
        _csv_line(row1), _csv_line(row2),
        _csv_line(row_short), _csv_line(row_no_close),
    ])
    backend = _netease_backend(_FakeResp(text=text))
    assert backend.get_klines("600519.SH", days=5) == [
        {"date": "2026-11-28", "open": 10.5, "close": 10.5, "high": 10.5,
         "low": 10.1, "volume": 0.0, "data_source": "netease_http"},
        {"date": "2026-11-27", "open": 1695.0, "close": 1700.5, "high": 1710.0,
         "low": 1690.0, "volume": 12345.0, "data_source": "netease_http"},
    ]


def test_netease_get_klines_unsupported_suffix_returns_empty():
    backend = _netease_backend(_FakeResp(text="anything"))
    assert backend.get_klines("600519.BJ", days=5) == []


# ---------------------------------------------------------------------------
# 批3：BaoStockBackend.get_klines
# ---------------------------------------------------------------------------

class _FakeBsResult:
    def __init__(self, rows):
        self._rows = list(rows)
        self._i = 0
        self.error_code = "0"

    def next(self):
        if self._i < len(self._rows):
            self._i += 1
            return True
        return False

    def get_row_data(self):
        return self._rows[self._i - 1]


class _FakeBsError:
    def __init__(self, code):
        self.error_code = code


class _FakeBs:
    def __init__(self, rows, login_ok=True):
        self._rows = rows
        self._login_ok = login_ok
        self.login_calls = 0
        self.logout_calls = 0
        self.queries = []

    def login(self):
        self.login_calls += 1
        return _FakeBsResult([]) if self._login_ok else _FakeBsError("100")

    def logout(self):
        self.logout_calls += 1

    def query_history_k_data_plus(self, code, fields, **kwargs):
        self.queries.append((code, fields))
        return _FakeBsResult(self._rows)


def _bs_backend() -> BaoStockBackend:
    backend = BaoStockBackend.__new__(BaoStockBackend)
    backend.timeout = 8
    backend._available = None
    return backend


def test_baostock_get_klines_row_mapping(monkeypatch):
    rows = [
        ["2026-11-27", "1695.0", "1710.0", "1690.0", "1700.5", "12345",
         "23000000.0", "1.2", "30.0", "8.5", "0.42"],
        ["2026-11-28", "1", "2", "3", "4"],  # 字段不足 11 → 跳过
        ["2026-11-29", "", "", "", "", "0", "0", "0", "0", "0", "0"],  # close 空 → 跳过
    ]
    fake = _FakeBs(rows)
    monkeypatch.setitem(sys.modules, "baostock", fake)
    backend = _bs_backend()
    result = backend.get_klines("600519.SH", days=5)
    assert result == [
        {"date": "2026-11-27", "open": 1695.0, "close": 1700.5, "high": 1710.0,
         "low": 1690.0, "volume": 12345.0, "data_source": "baostock",
         "pct_chg": 1.2, "pe_ttm": 30.0, "pb_mrq": 8.5, "turnover": 0.42},
    ]
    assert fake.login_calls == 1
    assert fake.logout_calls == 1
    assert fake.queries == [("sh.600519", "date,open,high,low,close,volume,amount,pctChg,peTTM,pbMRQ,turn")]


def test_baostock_login_failure_returns_empty(monkeypatch):
    fake = _FakeBs([], login_ok=False)
    monkeypatch.setitem(sys.modules, "baostock", fake)
    backend = _bs_backend()
    assert backend.get_klines("600519.SH", days=5) == []
    assert fake.login_calls == 1
    assert fake.logout_calls == 0  # 登录失败路径不会调用 logout（记录现状）


def test_baostock_unsupported_suffix_returns_empty(monkeypatch):
    fake = _FakeBs([])
    monkeypatch.setitem(sys.modules, "baostock", fake)
    backend = _bs_backend()
    assert backend.get_klines("600519.BJ", days=5) == []
    assert fake.login_calls == 0


# ---------------------------------------------------------------------------
# 批3：MultiSourceAggregator 纯函数护栏
# ---------------------------------------------------------------------------

def _aggregator() -> MultiSourceAggregator:
    return MultiSourceAggregator.__new__(MultiSourceAggregator)


def test_parse_snapshot_row_mapping():
    item = {
        "f12": "600519", "f13": 1, "f14": "贵州茅台", "f2": 1800.5,
        "f3": 1.23, "f7": 1.5, "f8": 0.42, "f6": 230000000, "f5": 12345,
        "f15": 1810.0, "f16": 1780.0, "f17": 1790.0, "f18": 1778.0,
        "f9": 30.0, "f23": 8.5, "f20": 2260000000000, "f4": 21.5,
    }
    assert MultiSourceAggregator._parse_snapshot_row(item) == {
        "ticker": "600519.SH",
        "company": "贵州茅台",
        "latest_close": 1800.5,
        "pct_chg": 1.23,
        "amplitude": 1.5,
        "turnover": 0.42,
        "amount": 230000000.0,
        "volume": 12345.0,
        "high": 1810.0,
        "low": 1780.0,
        "open": 1790.0,
        "previous_close": 1778.0,
        "prev_close": 1778.0,
        "pe": 30.0,
        "pb": 8.5,
        "market_cap": 2260000000000.0,
        "change_amount": 21.5,
        "sector": "",
    }
    assert MultiSourceAggregator._parse_snapshot_row({"f12": "000001", "f13": 0}) == {
        "ticker": "000001.SZ",
        "company": "",
        "latest_close": 0, "pct_chg": 0, "amplitude": 0, "turnover": 0,
        "amount": 0.0, "volume": 0.0,
        "high": 0, "low": 0, "open": 0, "previous_close": 0, "prev_close": 0,
        "pe": 0, "pb": 0, "market_cap": 0.0, "change_amount": 0,
        "sector": "",
    }


def test_parse_snapshot_bad_code_returns_empty():
    assert MultiSourceAggregator._parse_snapshot_row({"f12": "12", "f14": "X"}) == {}
    assert MultiSourceAggregator._parse_snapshot_row({"f14": "X"}) == {}
    assert MultiSourceAggregator._parse_snapshot_row({}) == {}


def test_is_better_field_value_rules():
    f = _aggregator()
    # 新值空/零 → False
    assert f._is_better_field_value(1, None) is False
    assert f._is_better_field_value(1, "") is False
    assert f._is_better_field_value(1, "  ") is False
    assert f._is_better_field_value(1, 0) is False
    # 旧值空 → True
    assert f._is_better_field_value(None, 5) is True
    assert f._is_better_field_value("", "abc") is True
    assert f._is_better_field_value(0, 5) is True
    # 数值比较（按绝对值）
    assert f._is_better_field_value(3, 5) is True
    assert f._is_better_field_value(5, 3) is False
    assert f._is_better_field_value(5, -6) is True
    assert f._is_better_field_value(-6, 5) is False
    # 字符串比较（按长度）
    assert f._is_better_field_value("ab", "abc") is True
    assert f._is_better_field_value("abc", "ab") is False
    assert f._is_better_field_value("abc", "abd") is False
    # 类型混杂 → False
    assert f._is_better_field_value("abc", 5) is False
    assert f._is_better_field_value(5, "abc") is False


def test_validate_klines_corrections_and_skips():
    agg = _aggregator()
    klines = [
        # 高低反转 → 交换（corrected+1）
        {"date": "2026-01-04", "open": 10.0, "high": 9.0, "low": 11.0,
         "close": 10.5, "volume": 100},
        # 最高 < max(开,收) → 拉高（corrected+1）；涨跌幅超 25% → 记疑
        {"date": "2026-01-05", "open": 10.5, "high": 10.6, "low": 10.4,
         "close": 14.0, "volume": 200,
         "pe_ttm": 30.0, "data_source": "baostock"},
        # 最低 > min(开,收) → 压低（corrected+1）；volume 空 → 0
        {"date": "2026-01-06", "open": 14.5, "high": 15.0, "low": 14.8,
         "close": 14.2, "volume": None},
        # close 空 → 整条跳过
        {"date": "2026-01-07", "open": 1.0, "high": 2.0, "low": 0.5,
         "close": None},
    ]
    result = agg._validate_klines(klines, "600519.SH")
    assert result == [
        {"date": "2026-01-04", "open": 10.0, "high": 11.0, "low": 9.0,
         "close": 10.5, "volume": 100},
        {"date": "2026-01-05", "open": 10.5, "high": 14.0, "low": 10.4,
         "close": 14.0, "volume": 200,
         "pe_ttm": 30.0, "data_source": "baostock"},
        {"date": "2026-01-06", "open": 14.5, "high": 15.0, "low": 14.2,
         "close": 14.2, "volume": 0},
    ]


def test_validate_klines_short_list_validated():
    # GI-20261217-014145-d3ec48：短列表不再是校验旁路，缺字段/零价/负价单行同样被拒，
    # 完整单行照常通过（旧契约 `is klines` 直通即缺陷本身）。
    agg = _aggregator()
    assert agg._validate_klines([{"date": "2026-01-04", "close": 1.0}], "600519.SH") == []
    assert agg._validate_klines([{"date": "2026-01-04", "close": 0.0}], "600519.SH") == []
    out = agg._validate_klines(
        [{"date": "2026-01-04", "open": 10.0, "high": 10.5, "low": 9.5,
          "close": 10.0, "volume": 100}],
        "600519.SH",
    )
    assert out and out[0]["close"] == 10.0
