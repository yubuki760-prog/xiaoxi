"""臆造 getter 问题回归锁。

问题本源：V7.10-V7.14「跨平台进化家族」从未实现，但代码把规划当既成现实：
1) _verify_core_imports 清单含 17 个幻影模块 → 导入验证永远报失败（臆造清单）；
2) _verify_cross_platform_modules 映射含 17 个幻影 getter + 对 0 参单例工厂
   硬塞 project_root → 大面积误报 FAIL（臆造 getter + 臆造调用约定）；
3) 懒加载段同款硬塞调用约定 → 8 个真实模块（0 参单例工厂）明明可用，
   却永远 TypeError 初始化失败（接入缺失）；
4) stock_anomaly_detector 模块级硬 import 幻影模块 universal_self_healing_manager
   → 整个模块不可导入（传导断链）。

修复契约：
- 清单/映射只列磁盘现实（模块与 getter 逐对真实可 import/getattr）；
- 工厂调用统一走 _invoke_optional_factory：按 inspect.signature 自省，
  0 参单例不塞参、1 参传 project_root；
- 可选集成降级为函数内 import（既有 try/except 兜底），模块级禁止硬依赖幻影。
"""
import ast
import importlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_PATH = ROOT / "core" / "ai_self_upgrade_engine.py"
ANOMALY_PATH = ROOT / "core" / "stock_anomaly_detector.py"

# 17 个磁盘不存在的幻影模块（臆造清单的全部内容）
PHANTOM_MODULES = [
    "cross_platform_evolution_executor",
    "cross_platform_effect_validator",
    "self_description_system",
    "cross_language_evolution_strategies",
    "cross_platform_dependency_manager",
    "deep_code_repair_engine",
    "evolution_aggression_metrics",
    "enhanced_dependency_tracker",
    "evolution_history_analyzer",
    "capability_fusion_engine",
    "global_operation_risk_manager",
    "universal_self_healing_manager",
    "evolution_capability_propagator",
    "ab_testing_framework",
    "decision_backtrace_analyzer",
    "evolution_pipeline_manager",
    "evolution_permission_manager",
]

# 8 个真实存在但为 0 参单例签名的工厂（旧代码统一硬塞 project_root）
ZERO_ARG_FACTORIES = [
    "get_multi_language_generator",
    "get_enhanced_self_healing",
    "get_capability_bus",
    "get_system_health_monitor",
    "get_adaptive_config",
    "get_stock_multi_timeframe_analyzer",
    "get_stock_capital_flow_analyzer",
    "get_stock_alert_system",
]


def _func_source(path: Path, func_name: str) -> str:
    """提取指定函数的源码段（同名函数全部拼接，防死区双胞胎漏检）。"""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    segments = [
        ast.get_source_segment(src, node) or ""
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == func_name
    ]
    return "\n".join(segments)


class TestPhantomListsAreGone:
    """清单/映射不得臆造：幻影条目清零，现存条目逐对真实。"""

    def test_verify_core_imports_matches_disk_reality(self):
        """导入验证清单必须与磁盘一致：真跑一遍，零失败。"""
        engine_cls = importlib.import_module("core.ai_self_upgrade_engine").AISelfUpgradeEngine
        result = engine_cls._verify_core_imports(object())
        assert result["success"] is True, f"清单仍含不存在/断链模块: {result['failed_modules']}"
        assert result["failed_modules"] == []

    def test_verify_cross_platform_mapping_has_no_phantom(self):
        """getter 映射表零幻影：清单里每个 (module, getter) 必须真实可 import/getattr。"""
        seg = _func_source(ENGINE_PATH, "_verify_cross_platform_modules")
        assert seg, "_verify_cross_platform_modules 应可提取源码段"
        for phantom in PHANTOM_MODULES:
            assert phantom not in seg, f"映射表仍含幻影模块 {phantom}"
        pairs = re.findall(r'"([\w]+)":\s*"([\w]+)"', seg)
        assert len(pairs) >= 20, f"映射表条目异常稀少: {len(pairs)}"
        for mod_name, getter_name in pairs:
            mod = importlib.import_module(f"core.{mod_name}")
            assert callable(getattr(mod, getter_name)), (
                f"core.{mod_name}.{getter_name} 不存在——映射表又臆造了 getter"
            )

    def test_verify_core_imports_source_has_no_phantom(self):
        """源码护栏：导入验证清单段不得再出现幻影模块名。"""
        seg = _func_source(ENGINE_PATH, "_verify_core_imports")
        assert seg, "_verify_core_imports 应可提取源码段"
        for phantom in PHANTOM_MODULES:
            assert phantom not in seg, f"导入清单仍含幻影模块 {phantom}"


class TestFactoryInvocationContract:
    """调用约定不得臆造：按工厂真实签名实例化。"""

    def test_invoke_optional_factory_adapts_to_real_signature(self):
        module = importlib.import_module("core.ai_self_upgrade_engine")
        helper = getattr(module, "_invoke_optional_factory", None)
        assert helper is not None, "缺少 _invoke_optional_factory 统一工厂调用约定"

        calls = {}

        def zero_arg_factory():
            calls["zero"] = calls.get("zero", 0) + 1
            return "singleton"

        def one_arg_factory(project_root):
            calls["one"] = str(project_root)
            return "with-root"

        assert helper(zero_arg_factory, "C:/proj") == "singleton"
        assert helper(one_arg_factory, "C:/proj") == "with-root"
        assert calls["zero"] == 1
        assert calls["one"] == "C:/proj"

    def test_lazy_init_no_longer_forces_project_root(self):
        """0 参单例工厂不得再被硬塞 project_root（懒加载与验证器统一走 helper）。"""
        src = ENGINE_PATH.read_text(encoding="utf-8")
        for fn in ZERO_ARG_FACTORIES:
            assert f"{fn}(self.project_root)" not in src, (
                f"{fn} 是 0 参单例工厂，禁止硬塞 project_root"
            )
        assert "_invoke_optional_factory(" in src, "懒加载/验证器应统一走 _invoke_optional_factory"


class TestOptionalIntegrationNotHardDependency:
    """可选集成不得硬依赖幻影模块。"""

    def test_stock_anomaly_detector_imports_despite_missing_healing_manager(self):
        """传导断链修复：幻影模块缺席时 stock_anomaly_detector 仍可导入。"""
        mod = importlib.import_module("core.stock_anomaly_detector")
        assert hasattr(mod, "get_stock_anomaly_detector")
        assert callable(mod.get_stock_anomaly_detector)

    def test_healing_integration_uses_existing_event_bus(self):
        src = ANOMALY_PATH.read_text(encoding="utf-8")
        assert "from core.universal_self_healing_manager import" not in src
        for func_name in ("_report_to_universal_manager", "_escalate_to_universal_manager"):
            seg = _func_source(ANOMALY_PATH, func_name)
            assert "EventType.SYSTEM_ERROR" in seg
            assert "component" in seg
            assert "message" in seg
            assert "details" in seg


def _stock_report():
    from core.stock_anomaly_detector import AnomalyReport, AnomalySeverity, AnomalyType

    return AnomalyReport(
        anomaly_id="a1", anomaly_type=AnomalyType.DATA_MISSING,
        severity=AnomalySeverity.HIGH, score=90, source="test",
        description="数据缺失", context={"symbol": "000001"},
    )


def _assert_stock_error_event(event_type, kwargs, expected_type):
    import core.event_bus as event_bus_module

    assert event_type is event_bus_module.EventType.SYSTEM_ERROR
    data = kwargs["data"]
    assert data["component"] == "stock_anomaly_detector"
    assert data["message"] == "数据缺失"
    assert data["details"]["domain"] == "stock"
    assert data["details"]["operation_type"] == "DATA_MISSING"
    assert data["details"]["failure_type"] == expected_type


def test_stock_anomaly_events_reach_existing_self_healing_contract(monkeypatch):
    import core.event_bus as event_bus_module
    from core.stock_anomaly_detector import AnomalyHistoryEntry, StockAnomalyDetector

    published = []

    class Bus:
        def publish(self, event_type, **kwargs):
            published.append((event_type, kwargs))
            return object()

    monkeypatch.setattr(event_bus_module, "get_event_bus", lambda: Bus())
    detector = object.__new__(StockAnomalyDetector)
    report = _stock_report()
    detector._report_to_universal_manager(report)
    entry = AnomalyHistoryEntry(report=report, final_status="escalated")
    detector._escalate_to_universal_manager(entry)

    assert len(published) == 2
    _assert_stock_error_event(*published[0], "high")
    _assert_stock_error_event(*published[1], "escalated")
    assert entry.final_status == "escalated"
    assert entry.resolution_time is None
