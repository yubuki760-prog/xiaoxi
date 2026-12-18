"""能力链空步骤、失败传播与上下文合并契约。"""
from __future__ import annotations

import pytest

from core.unified_capability_bus import (
    COMPOSITION_CONDITIONAL,
    COMPOSITION_PARALLEL,
    COMPOSITION_SEQUENTIAL,
    Capability,
    CapabilityChain,
    UnifiedCapabilityBus,
)


@pytest.fixture
def bus(tmp_path, monkeypatch):
    import core.unified_capability_bus as module

    monkeypatch.setattr(module, "CAPABILITY_BUS_DIR", tmp_path)
    monkeypatch.setattr(module, "CAPABILITIES_FILE", tmp_path / "capabilities.json")
    monkeypatch.setattr(module, "PROVIDERS_FILE", tmp_path / "providers.json")
    monkeypatch.setattr(module, "STATISTICS_FILE", tmp_path / "statistics.json")
    monkeypatch.setattr(module, "INVOCATIONS_FILE", tmp_path / "invocations.json")
    instance = UnifiedCapabilityBus()
    instance._event_bus_initialized = True
    return instance


def _register(bus: UnifiedCapabilityBus, name: str, handler, cap_id: str = "") -> str:
    cap = Capability(
        id=cap_id,
        name=name,
        domain="system",
        provider_module="test_provider",
        handler=handler,
    )
    assert bus.register_capability(cap) is True
    return cap.id


def test_empty_parallel_chain_succeeds_without_threadpool_error(bus):
    chain = bus.compose_chain([], composition_type=COMPOSITION_PARALLEL)

    result = bus.execute_chain(chain)

    assert result["success"] is True
    assert result["step_results"] == []
    assert result["steps_total"] == 0


def test_empty_sequential_chain_succeeds(bus):
    chain = CapabilityChain(steps=[], composition_type=COMPOSITION_SEQUENTIAL)

    result = bus.execute_chain(chain)

    assert result["success"] is True
    assert result["steps_succeeded"] == 0


def test_conditional_chain_stops_after_failed_step(bus):
    calls: list[str] = []

    def fail(_data):
        calls.append("fail")
        raise RuntimeError("boom")

    def later(_data):
        calls.append("later")
        return {"ok": True}

    fail_id = _register(bus, "fail_step", fail)
    later_id = _register(bus, "later_step", later)
    chain = bus.compose_chain(
        [{"capability_id": fail_id}, {"capability_id": later_id}],
        composition_type=COMPOSITION_CONDITIONAL,
    )

    result = bus.execute_chain(chain)

    assert result["success"] is False
    assert calls == ["fail"]
    assert result["steps_succeeded"] == 0


def test_sequential_chain_merges_non_dict_output_under_prev_result(bus):
    first = _register(bus, "text_step", lambda _data: "plain")
    seen: list[dict] = []

    def second(data):
        seen.append(data)
        return {"done": True}

    second_id = _register(bus, "observe_step", second)
    chain = bus.compose_chain(
        [{"capability_id": first}, {"capability_id": second_id}],
        composition_type=COMPOSITION_SEQUENTIAL,
        context={"seed": 1},
    )

    result = bus.execute_chain(chain)

    assert result["success"] is True
    assert seen[0]["seed"] == 1
    assert seen[0]["result"] == "plain"
