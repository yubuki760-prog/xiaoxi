"""P384: capability registry must reject or normalize malformed external input.

The registry sits on the AIController startup/plugin path.  A bad persisted
``CapabilityInfo`` row, a duplicate registration with a broken ``info`` object,
or a non-mapping execution request must not take capability discovery down.
Valid registrations, dependency checks and execution results keep their
existing contract.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.capability_registry import (
    Capability,
    CapabilityInfo,
    CapabilityPriority,
    CapabilityRegistry,
    CapabilityStatus,
)


class _StubCapability(Capability):
    def __init__(self, name: str = "stub", **info_kwargs: Any) -> None:
        super().__init__()
        self._info = CapabilityInfo(name=name, **info_kwargs)
        self.seen_context: Any = None
        self.seen_request: Any = None

    def _create_info(self) -> CapabilityInfo:
        assert self._info is not None
        return self._info

    def initialize(self, context: dict[str, Any]) -> bool:
        self.seen_context = context
        return True

    def execute(self, request: dict[str, Any]) -> dict[str, Any]:
        self.seen_request = request
        return {"echo": request}


@pytest.fixture
def registry() -> Any:
    CapabilityRegistry.reset_instance()
    reg = CapabilityRegistry()
    yield reg
    CapabilityRegistry.reset_instance()


def _active_stub(reg: Any, name: str = "stub", **info_kwargs: Any) -> _StubCapability:
    cap = _StubCapability(name, **info_kwargs)
    assert reg.register(cap) is True
    assert reg.initialize_capability(name, {}) is True
    return cap


def test_info_from_dict_normalizes_bad_enums_and_collections() -> None:
    info = CapabilityInfo.from_dict(
        {
            "name": "cap",
            "priority": "not-a-priority",
            "status": "not-a-status",
            "dependencies": None,
            "tags": "alpha",
            "metadata": ["not", "a", "mapping"],
            "error_count": -4,
            "call_count": "7",
            "avg_response_time": float("nan"),
        }
    )
    assert info.priority is CapabilityPriority.NORMAL
    assert info.status is CapabilityStatus.REGISTERED
    assert info.dependencies == []
    assert info.tags == ["alpha"]
    assert info.metadata == {}
    assert info.error_count == 0
    assert info.call_count == 7
    assert info.avg_response_time == 0.0


@pytest.mark.parametrize("payload", [None, [], {}, {"name": ""}, {"name": 7}])
def test_info_from_dict_rejects_invalid_name(payload: Any) -> None:
    with pytest.raises(ValueError, match="能力"):
        CapabilityInfo.from_dict(payload)


def test_register_rejects_broken_capability_and_blank_name(registry: Any) -> None:
    assert registry.register(None) is False
    assert registry.register(object()) is False
    assert registry.register(_StubCapability("")) is False
    assert registry.register(_StubCapability(cast(Any, None))) is False
    assert registry.get_registry_summary().startswith("0个能力")


def test_register_capability_normalizes_name_and_tags(registry: Any) -> None:
    assert registry.register_capability(name=None) is False
    assert registry.register_capability(name="   ") is False
    assert registry.register_capability(name="ok", tags=None) is True
    assert registry.register_capability(name="tagged", tags=["a", None, 3]) is True
    tagged = registry.get_info("tagged")
    assert tagged is not None
    assert tagged.tags == ["a", "3"]
    ok = registry.get_info("ok")
    assert ok is not None
    assert ok.metadata["display_name"] == "ok"


def test_lookup_and_unregister_tolerate_non_string_names(registry: Any) -> None:
    assert registry.get(None) is None
    assert registry.get_info(7) is None
    assert registry.unregister(None) is False
    ok, missing = registry.check_dependencies(None)
    assert ok is False
    assert missing


def test_initialize_and_execute_normalize_none_payloads(registry: Any) -> None:
    cap = _active_stub(registry)
    assert registry.initialize_capability("stub", None) is True
    assert cap.seen_context == {}

    result = registry.execute("stub", None)
    assert result["success"] is True
    assert result["capability"] == "stub"
    assert cap.seen_request == {}

    missing = registry.execute(None, {})
    assert missing["success"] is False


def test_list_capabilities_bad_filters_do_not_raise(registry: Any) -> None:
    _active_stub(registry, tags=["alpha"])
    assert registry.list_capabilities(status="active") != []
    assert registry.list_capabilities(status="bogus") == []
    assert registry.list_capabilities(priority="bogus") == []
    assert registry.list_capabilities(tag=7) == []
    assert len(registry.list_capabilities(tag="alpha")) == 1


def test_category_views_survive_malformed_metadata(registry: Any) -> None:
    _active_stub(registry, metadata=None, tags=None)
    assert "uncategorized" in registry.list_categories()
    tree = registry.get_category_tree()
    assert tree["children"]["uncategorized"]["count"] == 1
    assert "1个能力" in registry.get_registry_summary()


def test_health_interval_invalid_falls_back_to_default(registry: Any) -> None:
    registry.start_health_monitoring(None)
    try:
        assert registry._health_check_interval == 60.0
    finally:
        registry.stop_health_monitoring()
