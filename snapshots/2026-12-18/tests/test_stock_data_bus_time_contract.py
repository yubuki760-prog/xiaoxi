"""数据总线 TTL 与 ISO 时间过滤必须按真实时间而非字符串。"""
from __future__ import annotations

import threading
from datetime import UTC, datetime
from pathlib import Path

from core.stock_data_bus import StockDataBus, StockDataPacket


def _bus(tmp_path):
    bus = StockDataBus.__new__(StockDataBus)
    bus._cache_lock = threading.RLock()
    bus._lock = threading.RLock()
    bus._cache = {}
    bus._cache_index = {}
    bus._cache_size = 100
    bus._cache_ttl_seconds = 42
    bus._subscriptions = {}
    bus._replay_lock = threading.RLock()
    bus._replay_buffer = []
    bus._replay_buffer_size = 10
    bus._replay_sequence = 0
    bus._statistics = None
    bus._delivery_times = []
    bus._stats_lock = threading.RLock()
    bus._delivery_log = []
    bus._log_retention = 10
    bus._event_bus = None
    bus._persistence_dir = Path(tmp_path)
    bus._persist_packet = lambda packet: None
    bus._update_statistics = lambda *args: None
    bus._log_delivery = lambda packet, results, elapsed: {}
    return bus


def _packet(data_id, timestamp, ttl=300):
    return StockDataPacket(
        data_id=data_id,
        data_type="market",
        stock_code="600000",
        timestamp=timestamp,
        received_at=timestamp,
        ttl_seconds=ttl,
    )


def test_publish_applies_bus_default_ttl_only_when_not_explicit(tmp_path):
    bus = _bus(tmp_path)
    forever = _packet("p1", datetime.now(UTC).isoformat(), ttl=0)
    forever.ttl_explicit = True
    bus.publish(forever, sync_to_event_bus=False)
    assert bus.get_by_id("p1").ttl_seconds == 0

    default_packet = StockDataPacket(data_id="p2", data_type="market", stock_code="600000")
    bus.publish(default_packet, sync_to_event_bus=False)
    assert bus.get_by_id("p2").ttl_seconds == 42

    explicit = _packet("p3", datetime.now(UTC).isoformat(), ttl=9)
    explicit.ttl_explicit = True
    bus.publish(explicit, sync_to_event_bus=False)
    assert bus.get_by_id("p3").ttl_seconds == 9


def test_query_since_handles_z_and_offset_equivalently(tmp_path):
    bus = _bus(tmp_path)
    early = _packet("early", "2026-12-15T08:00:00+00:00")
    late = _packet("late", "2026-12-15T08:00:01Z")
    bus._add_to_cache(early)
    bus._add_to_cache(late)

    rows = bus.query_cache(
        data_type="market", stock_code="600000", since="2026-12-15T16:00:00+08:00"
    )

    assert [p.data_id for p in rows] == ["late", "early"]


def test_get_latest_compares_instant_not_timestamp_text(tmp_path):
    bus = _bus(tmp_path)
    offset_new = _packet("offset", "2026-12-15T16:00:01+08:00")
    z_old = _packet("zulu", "2026-12-15T08:00:00Z")
    bus._add_to_cache(offset_new)
    bus._add_to_cache(z_old)

    latest = bus.get_latest("market", "600000")

    assert latest.data_id == "offset"


def test_expired_packet_with_invalid_timestamp_is_not_immortal(tmp_path):
    packet = _packet("bad", "not-a-time", ttl=1)
    packet.received_at = "not-a-time"

    # 无法解析时间时不能假装未过期；由缓存清理按异常数据处理。
    assert packet.is_expired(datetime.now(UTC)) is True
