# -*- coding: utf-8 -*-
"""stock_data_bus 类型比较错（TDD 红相 → 绿相锁定）。

问题：_invoke_optional_factory 按“参数个数”猜语义，把 project_root
硬塞进 get_stock_data_bus(cache_size: int, ...) 的配置位，
导致 max(1, "str") 类型比较炸；构造半初始化后 __del__ 再炸出 warning。

修复契约：
- helper 按首参“名字语义”判定：含 root/dir/path（project_root/data_dir/
  base_dir）→ 传 project_root；否则（cache_size/quality_threshold 等配置位）
  → factory() 用其默认配置，绝不臆造传参；
- 不可自省时 factory()（诚实失败优先于臆造传参）；
- __del__ 只清理完整构造的实例（构造未完成 = 无资源可清理）。
"""
import inspect
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE_PATH = ROOT / "core" / "ai_self_upgrade_engine.py"


@pytest.fixture()
def helper():
    module = importlib.import_module("core.ai_self_upgrade_engine")
    fn = getattr(module, "_invoke_optional_factory", None)
    assert fn is not None, "缺少 _invoke_optional_factory 统一工厂调用约定"
    return fn


class TestConfigFirstParamNotInjected:
    """配置语义首参绝不被塞 project_root。"""

    def test_stock_data_bus_constructs_via_helper(self, helper):
        """本次问题主体：helper 调 get_stock_data_bus 不得类型比较炸。"""
        bus_mod = importlib.import_module("core.stock_data_bus")
        bus_mod.reset_stock_data_bus()
        try:
            bus = helper(bus_mod.get_stock_data_bus, str(ROOT))
            assert isinstance(bus, bus_mod.StockDataBus), "helper 应返回 StockDataBus 实例"
            assert isinstance(bus._cache_size, int), (
                "cache_size 配置位不得收到 project_root 路径字符串"
            )
            assert bus._cache_size == bus_mod.StockDataBus.DEFAULT_CACHE_SIZE
        finally:
            bus_mod.reset_stock_data_bus()

    def test_config_first_param_fake_factory_gets_defaults(self, helper):
        received = {}

        def config_factory(cache_size: int = 5):
            received["args"] = cache_size
            return "config-default"

        assert helper(config_factory, "C:/proj") == "config-default"
        assert received["args"] == 5, "配置位不得被塞 project_root"

    def test_all_default_config_params_fake_factory(self, helper):
        received = {}

        def multi_config_factory(quality_threshold: float = 0.8, window: int = 10):
            received["t"] = quality_threshold
            received["w"] = window
            return "multi"

        assert helper(multi_config_factory, "C:/proj") == "multi"
        assert received == {"t": 0.8, "w": 10}

    def test_backtest_and_quality_monitor_construct_via_helper(self, helper):
        """另两个同族配置首参工厂（initial_capital / quality_threshold）。"""
        bt_mod = importlib.import_module("core.stock_backtest_engine")
        qm_mod = importlib.import_module("core.stock_data_quality_monitor")
        bt = helper(bt_mod.get_stock_backtest_engine, str(ROOT))
        qm = helper(qm_mod.get_stock_data_quality_monitor, str(ROOT))
        assert bt is not None and qm is not None


class TestRootSemanticFirstParam:
    """路径语义首参（root/dir/path）继续收到 project_root。"""

    @pytest.mark.parametrize("param_name", ["project_root", "data_dir", "base_dir", "root", "path"])
    def test_root_like_first_param_receives_project_root(self, helper, param_name):
        factory_name = eval(f"lambda {param_name}=None: {param_name}")
        assert helper(factory_name, "C:/proj") == "C:/proj", (
            f"首参 {param_name} 属路径语义，应收到 project_root"
        )

    def test_zero_arg_factory_still_no_args(self, helper):
        calls = []

        def singleton():
            calls.append(1)
            return "singleton"

        assert helper(singleton, "C:/proj") == "singleton"
        assert len(calls) == 1


class TestUnintrospectableFactory:
    """不可自省时诚实 factory()，绝不臆造传参。"""

    def test_unintrospectable_callable_called_without_args(self, helper):
        class Odd:
            @property
            def __signature__(self):
                raise ValueError("signature unavailable")

            def __call__(self):
                return "default"

        assert helper(Odd(), "C:/proj") == "default"


class TestPartialConstructionDelSafety:
    """表现点收口：半初始化对象析构不得再炸出 warning。"""

    def test_del_tolerates_partial_construction(self, capsys):
        bus_mod = importlib.import_module("core.stock_data_bus")
        obj = bus_mod.StockDataBus.__new__(bus_mod.StockDataBus)  # 不跑 __init__
        obj.__del__()  # 不得抛、不得打印 warning
        out = capsys.readouterr().out
        assert "Warning" not in out, "半初始化对象析构不应产生异常警告噪声"


class TestSourceGuard:
    """源码护栏：helper 必须按形参名语义判定，不得按个数臆造。"""

    def test_helper_source_uses_param_name_semantics(self, helper):
        src = inspect.getsource(helper)
        assert ".name" in src, "helper 应按形参名字语义判定"
        for hint in ("root", "dir", "path"):
            assert hint in src, f"helper 应识别路径语义提示 {hint!r}"
