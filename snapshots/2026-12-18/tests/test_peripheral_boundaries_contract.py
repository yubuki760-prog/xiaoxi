"""Task16：外围域依赖清单、私有访问与幂等事件接入契约。"""
from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace

from core import peripheral_boundaries as boundaries

ROOT = Path(__file__).resolve().parent.parent


def _assert_file_private_access_clean(relative, exceptions):
    source = (ROOT / relative).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=relative)
    unexpected = [
        (line, attr)
        for line, attr in boundaries.controller_private_references(tree)
        if (relative, attr) not in exceptions
    ]
    assert not unexpected, relative


def _assert_domain_sources_clean(name, domain):
    assert domain["prefixes"], name
    assert domain["allowed_dependencies"], name
    assert domain["owner"], name
    assert domain["exit_condition"], name
    files = boundaries.domain_files(ROOT, name)
    assert files, name
    exceptions = {
        (item["file"], item["attribute"])
        for item in domain.get("private_access_exceptions", ())
    }
    for relative in files:
        _assert_file_private_access_clean(relative, exceptions)


def test_every_declared_domain_has_real_modules_and_narrow_ports():
    assert set(boundaries.DOMAINS) == {
        "stock", "learning", "evolution", "tools", "plugins", "publishing",
    }
    for name, domain in boundaries.DOMAINS.items():
        _assert_domain_sources_clean(name, domain)


def test_new_private_controller_access_is_reported_with_source_line():
    tree = ast.parse(
        "class X:\n"
        "    def run(self, controller):\n"
        "        return controller._private_state\n"
        "    def ok(self, port):\n"
        "        return port.current_cognition\n"
    )
    hits = boundaries.controller_private_references(tree)
    assert hits == [(3, "_private_state")]


def test_real_peripheral_sources_have_no_new_controller_private_access():
    report = boundaries.audit_private_accesses(ROOT)
    assert report["new_violations"] == []
    assert report["scanned_files"] > 40
    assert {(item["file"], item["attribute"]) for item in report["baseline_exceptions"]} == {
        ("core/action_executor.py", "_ai_controller_ref"),
    }
    for domain in boundaries.DOMAINS.values():
        for exception in domain.get("private_access_exceptions", ()):
            assert exception["reason"]
            assert exception["owner"]
            assert exception["exit_task"]


def test_allowed_dependency_list_executes_against_module_graph():
    graph = {
        "modules": {
            "core.stock_news_learning": {"imports": [("core.config", "from")]},
            "core.self_learning_engine": {"imports": [("core.ai_controller_helpers", "from")]},
            "core.native_engine": {"imports": [("core.gui", "from")]},
        },
    }
    report = boundaries.evaluate_import_edges(graph)
    assert report["new_violations"] == [{
        "domain": "learning",
        "source": "core.self_learning_engine",
        "target": "core.ai_controller_helpers",
    }]
    assert [(item["source"], item["target"]) for item in report["baseline_exceptions"]] == [
        ("core.native_engine", "core.gui"),
    ]


def test_real_peripheral_allowed_lists_have_no_new_entry_violations():
    sys.path.insert(0, str(ROOT / "tools" / "arch_health"))
    from _dep_graph import build_graph  # ty: ignore[unresolved-import]

    report = boundaries.evaluate_import_edges(build_graph())
    assert report["new_violations"] == []


def test_cognition_port_reads_only_declared_snapshot():
    from core.learning_context_port import CognitionContextPort

    owner = SimpleNamespace(current_cognition={"recommended_temperature": 0.4})
    port = CognitionContextPort(owner)
    assert port.recommended_temperature() == 0.4
    assert port.snapshot() == {"recommended_temperature": 0.4}

    class Denied:
        def __getattr__(self, name):
            raise AttributeError(name)

    assert CognitionContextPort(Denied()).recommended_temperature() is None

    for bad in (float("nan"), float("inf"), float("-inf"), True, "0.4"):
        owner = SimpleNamespace(current_cognition={"recommended_temperature": bad})
        assert CognitionContextPort(owner).recommended_temperature() is None

    owner = SimpleNamespace(current_cognition={"recommended_temperature": 0.0})
    assert CognitionContextPort(owner).recommended_temperature() == 0.0


def test_action_executor_uses_injected_cognition_port(monkeypatch):
    from core import action_executor, config

    captured = {}

    def fake_llm(_messages, options=None):
        captured.update(options or {})
        return {"success": True, "content": "ok"}

    monkeypatch.setattr(config, "call_ollama_safe", fake_llm)
    executor = action_executor.ActionExecutor(log_callback=lambda *_: None)
    executor.cognition_port = SimpleNamespace(
        recommended_temperature=lambda: 0.25,
    )
    result = executor._call_llm_for_content("prompt", "task")
    assert result == "ok"
    assert captured["temperature"] == 0.25

    captured.clear()
    executor.cognition_port = SimpleNamespace(recommended_temperature=lambda: 0.0)
    assert executor._call_llm_for_content("prompt", "task") == "ok"
    assert captured["temperature"] == 0.0


def test_action_executor_failure_message_does_not_direct_to_retired_ollama(monkeypatch):
    from core import action_executor, config

    def fail_llm(*_args, **_kwargs):
        message = "provider unavailable"
        raise RuntimeError(message)

    monkeypatch.setattr(config, "call_ollama_safe", fail_llm)
    executor = action_executor.ActionExecutor(log_callback=lambda *_: None)
    result = executor._call_llm_for_content("prompt", "task")
    assert "检查当前模型 Provider 配置与服务状态" in result
    assert "Ollama 服务状态" not in result


def test_stock_alert_bus_monitoring_is_idempotent(monkeypatch):
    from core import stock_alert_system as module

    class Bus:
        def __init__(self):
            self.subscriptions = []
            self.removed = []

        def subscribe(self, **kwargs):
            sub_id = f"sub-{len(self.subscriptions) + 1}"
            self.subscriptions.append((sub_id, kwargs["subscriber_name"]))
            return sub_id

        def unsubscribe(self, sub_id):
            self.removed.append(sub_id)
            return True

    bus = Bus()
    monkeypatch.setattr(module, "_HAS_DATA_BUS", True)
    monkeypatch.setattr(module, "get_stock_data_bus", lambda: bus)
    alert = object.__new__(module.StockAlertSystem)
    alert._bus_subscription_ids = []

    assert alert.start_bus_monitoring() is True
    assert alert.start_bus_monitoring() is True
    assert len(bus.subscriptions) == 7
    assert len(alert._bus_subscription_ids) == 7

    alert.stop_bus_monitoring()
    assert len(bus.removed) == 7
    assert alert._bus_subscription_ids == []
    alert.stop_bus_monitoring()
    assert len(bus.removed) == 7


def test_stock_alert_start_failure_rolls_back_partial_subscriptions(monkeypatch):
    from core import stock_alert_system as module

    class FailingBus:
        def __init__(self):
            self.removed = []

        def subscribe(self, **kwargs):
            if kwargs["subscriber_name"] == "stock_alert_system_prediction":
                message = "bus unavailable"
                raise RuntimeError(message)
            return kwargs["subscriber_name"]

        def unsubscribe(self, sub_id):
            self.removed.append(sub_id)

    bus = FailingBus()
    monkeypatch.setattr(module, "_HAS_DATA_BUS", True)
    monkeypatch.setattr(module, "get_stock_data_bus", lambda: bus)
    alert = object.__new__(module.StockAlertSystem)
    alert._bus_subscription_ids = []

    assert alert.start_bus_monitoring() is False
    assert len(bus.removed) == 2
    assert alert._bus_subscription_ids == []


def test_stock_launcher_context_and_basic_indicators_work_without_controller():
    from core.stock_launcher import StockAppContext
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    context = StockAppContext()
    assert context.project_root == ROOT
    assert context.env == {}

    klines = []
    for index in range(80):
        close = 10.0 + index * 0.05
        klines.append({
            "open": close - 0.03, "high": close + 0.1,
            "low": close - 0.08, "close": close, "volume": 1000 + index,
        })
    result = TechnicalIndicatorEngine().analyze(klines)
    assert result["available"] is True
    assert result["kline_count"] == 80
    assert {"macd", "rsi14", "ma"} <= set(result)
    assert {"macd", "signal", "histogram"} <= set(result["macd"])
    assert {"ma5", "ma10", "ma20", "ma60"} <= set(result["ma"])


def test_chat_and_chapter_services_construct_without_peripheral_modules():
    import sys

    blocked_prefixes = (
        "core.stock_", "core.self_learning", "core.self_evolution",
        "core.plugin_auto_loader", "core.code_executor",
    )

    class NoPeripheralImport:
        def find_spec(self, fullname, _path=None, _target=None):
            if fullname.startswith(blocked_prefixes):
                message = f"peripheral import during main service construction: {fullname}"
                raise AssertionError(message)

    from core.chapter_application_service import ChapterApplicationService
    from core.chat_application_service import ChatApplicationService

    blocker = NoPeripheralImport()
    sys.meta_path.insert(0, blocker)
    try:
        chat = ChatApplicationService(SimpleNamespace())
        chapter = ChapterApplicationService(SimpleNamespace(), {"task_id": "t1"})
    finally:
        sys.meta_path.remove(blocker)
    assert chat.ports is not None
    assert chapter.task_id == "t1"
