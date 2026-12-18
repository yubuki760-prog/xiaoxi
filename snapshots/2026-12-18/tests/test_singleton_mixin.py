"""SingletonMixin 行为契约测试（C1 批2c-i · 红灯先行）。

契约 8 条 = 35 个变体甲站点迁移的零行为变化验收标准（见
test_output/方案_C1批2c_单例样板族DRY提取_20261018.md 第五节）。
"""
import threading

import pytest

from core.singleton_mixin import SingletonMixin


class _Alpha(SingletonMixin):
    def __init__(self, tag: str = "a") -> None:
        self.init_calls = self.__dict__.get("init_calls", 0) + 1
        if self._initialized:
            return
        self._initialized = True
        self.tag = tag


class _Beta(SingletonMixin):
    def __init__(self) -> None:
        if self._initialized:
            return
        self._initialized = True


class _Probe(SingletonMixin):
    def __init__(self) -> None:
        self.saw_instance_attr = "_initialized" in self.__dict__
        self._initialized = True


class _GammaParent:
    """父类无自定义 __new__（迁移前置条件）。"""

    def __init__(self) -> None:
        self.parent_inited = True


class _Gamma(SingletonMixin, _GammaParent):
    def __init__(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        super().__init__()


class _AlphaChild(_Alpha):
    pass


@pytest.fixture(autouse=True)
def _reset_singletons():
    """用例隔离：每例前重置测试类单例（防跨用例计数累积）。"""
    for cls in (_Alpha, _Beta, _Probe, _Gamma, _AlphaChild):
        cls.reset_instance()
    yield


def test_same_class_returns_same_instance():
    assert _Alpha() is _Alpha()


def test_cross_class_instances_isolated():
    assert _Alpha() is not _Beta()


def test_per_class_lock_not_shared():
    assert hasattr(_Alpha, "_lock") and hasattr(_Beta, "_lock")
    assert _Alpha._lock is not _Beta._lock


def test_initialized_preset_in_new():
    # __new__ 预置实例属性 _initialized=False（A8 语义：遮蔽类级默认）
    assert _Probe().saw_instance_attr is True


def test_init_guard_runs_init_once():
    first = _Alpha("first")
    second = _Alpha("second")
    assert first is second
    assert first.init_calls == 2  # __init__ 两次进入
    assert first.tag == "first"  # 守卫生效：第二次早退未覆盖


def test_concurrent_construction_single_instance():
    results: list = []
    barrier = threading.Barrier(32)
    lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        obj = _Beta()
        with lock:
            results.append(id(obj))

    threads = [threading.Thread(target=worker) for _ in range(32)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 32
    assert len(set(results)) == 1


def test_reset_recreates_and_legacy_alias_works():
    a1 = _Alpha()
    _Alpha.reset_instance()
    a2 = _Alpha()
    assert a1 is not a2
    _Alpha.reset_instance_for_test()  # 旧名薄别名（删名=破坏调用方=禁止）
    a3 = _Alpha()
    assert a3 is not a2


def test_get_instance_matches_direct_construction():
    assert _Alpha.get_instance() is _Alpha()


def test_inheritance_chain_mro_ok():
    g = _Gamma()
    assert isinstance(g, _GammaParent)
    assert g.parent_inited is True
    assert _Gamma.__mro__.index(SingletonMixin) < _Gamma.__mro__.index(_GammaParent)
    assert g is _Gamma()


def test_subclass_gets_own_instance_slot():
    # per-class 槽语义：子类不共享父类实例（迁移时逐站点核查无被子类化站点）
    assert _AlphaChild() is not _Alpha()
