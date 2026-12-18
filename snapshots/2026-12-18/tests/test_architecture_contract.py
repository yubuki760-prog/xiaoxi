"""架构依赖契约：新增非法边红灯，基线存量例外不阻断。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH_DIR = ROOT / "tools" / "arch_health"
if str(ARCH_DIR) not in sys.path:
    sys.path.insert(0, str(ARCH_DIR))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ARCH_DIR / "architecture_contract.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


contract = _load("arch_health_architecture_contract")


def _graph(edges: dict[str, list[str]]) -> dict:
    modules = {}
    for source, targets in edges.items():
        modules[source] = {
            "package": source.split(".")[0],
            "imports": [(target, "from") for target in targets],
        }
    return {"graph_version": 2, "modules": modules}


def test_new_integration_to_controller_private_is_violation():
    graph = _graph({
        "core.ai_controller": [],
        "core.stock_news_learning": ["core.ai_controller"],
    })
    report = contract.evaluate(graph, baseline=[])
    assert report["new_violation_count"] == 1
    violation = report["new_violations"][0]
    assert violation["code"] == "integration-to-controller"
    assert violation["source"] == "core.stock_news_learning"
    assert violation["target"] == "core.ai_controller"


def test_learning_private_controller_access_is_reported_as_new_violation():
    graph = _graph({
        "core.self_learning_engine": ["core.ai_controller"],
        "core.self_evolution_engine": ["core.ai_controller"],
        "core.learning_context_port": [],
    })
    report = contract.evaluate(graph, baseline=[])
    violations = [
        item for item in report["new_violations"]
        if item["code"] == "integration-to-controller"
    ]
    assert {(item["source"], item["target"]) for item in violations} == {
        ("core.self_learning_engine", "core.ai_controller"),
        ("core.self_evolution_engine", "core.ai_controller"),
    }


def test_learning_context_port_is_the_narrow_allowed_dependency():
    graph = _graph({
        "core.self_learning_engine": ["core.learning_context_port"],
        "core.self_evolution_engine": ["core.learning_context_port"],
        "core.learning_context_port": [],
    })
    report = contract.evaluate(graph, baseline=[])
    assert report["new_violation_count"] == 0


def test_controller_mixins_cannot_bypass_peripheral_rules():
    graph = _graph({
        "core.ai_controller_helpers": ["core.ai_controller_runtime_mixin"],
        "core.stock_news_learning": ["core.ai_controller_helpers"],
        "core.ai_controller_component_init_mixin": ["core.stock_alert_system"],
    })
    report = contract.evaluate(graph, baseline=[])
    violations = {
        (item["code"], item["source"], item["target"])
        for item in report["new_violations"]
    }
    assert violations == {
        ("integration-to-controller", "core.stock_news_learning", "core.ai_controller_helpers"),
        ("controller-to-integration", "core.ai_controller_component_init_mixin", "core.stock_alert_system"),
    }


def test_learning_application_service_is_not_classified_as_peripheral_engine():
    assert not contract._is_integration("core.learning_application_service")
    assert not contract._is_integration("core.learning_context_port")
    assert contract._is_integration("core.self_learning_engine")


def test_core_application_services_are_classified_and_cannot_depend_on_gui():
    services = (
        "core.chat_application_service", "core.chapter_application_service",
        "core.outline_application_service", "core.recovery_control_application_service",
        "core.learning_application_service", "core.project_creation_service",
    )
    assert all(contract._logical_layer(name) == "application" for name in services)
    graph = _graph({
        "core.chat_application_service": ["core.gui"],
        "core.gui": [],
    })
    report = contract.evaluate(graph, baseline=[])
    assert any(item["code"] == "application-to-entry" for item in report["new_violations"])


def test_real_application_services_have_no_new_entry_or_peripheral_controller_edges():
    graph = contract.build_graph()
    report = contract.evaluate(graph, baseline=contract.load_baseline())
    unexpected = [
        item for item in report["new_violations"]
        if item["code"] in {"application-to-entry", "domain-inward-boundary", "integration-to-controller"}
    ]
    assert unexpected == []


def test_new_platform_to_business_is_violation_and_baseline_is_grandfathered():
    graph = _graph({
        "core.paths": ["core.outline_manager"],
        "core.outline_manager": [],
    })
    baseline = [{
        "source": "core.paths",
        "target": "core.outline_manager",
        "code": "platform-to-business",
        "reason": "fixture existing",
        "exit_task": "Task 18",
    }]
    old = contract.evaluate(graph, baseline=baseline)
    assert old["new_violation_count"] == 0
    assert old["baseline_violation_count"] == 1

    graph["modules"]["core.paths"]["imports"].append(("core.ai_controller", "from"))
    new = contract.evaluate(graph, baseline=baseline)
    assert new["new_violation_count"] == 1
    assert new["new_violations"][0]["target"] == "core.ai_controller"


def test_application_may_use_domain_but_not_gui_or_integration():
    graph = _graph({
        "application.chapters": ["domain.quality", "core.gui"],
        "domain.quality": [],
        "core.gui": [],
    })
    report = contract.evaluate(graph, baseline=[])
    codes = {item["code"] for item in report["new_violations"]}
    assert "application-to-entry" in codes
    assert not any(item["target"] == "domain.quality" for item in report["new_violations"])


def test_baseline_roundtrip_and_real_graph_have_no_unregistered_new_edges(tmp_path):
    baseline_path = tmp_path / "architecture_baseline.json"
    baseline_path.write_text(json.dumps({"exceptions": []}), encoding="utf-8")
    baseline = contract.load_baseline(baseline_path)
    assert baseline == []

    graph = _graph({"core.paths": ["core.config"], "core.config": []})
    report = contract.evaluate(graph, baseline=[])
    assert report["new_violation_count"] == 0
    assert report["rule_count"] >= 5
