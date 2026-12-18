"""C1 批2c 迁移行为等价契约（红灯先行）——2c-ii 核心中枢 5 站 + 2c-iii 语言/设定 5 站 + 2c-iv 质量/自愈 5 站 + 2c-v 叙事/规划 3 站。

2c-ii：capability_registry / event_bus / cross_novel_learning_system /
cross_domain_learning_bridge / unified_error_handler（换补 enhanced_event_bus，
后者实测为模块级懒构造非类级单例样板，按方案移出）。
2c-iii：chinese_semantic_tokenizer / setting_version_tracker / setting_evolution_engine /
setting_protection_guard / user_constraint_ledger。
2c-iv：unified_quality_pipeline / capability_degradation / enhanced_self_healing /
self_healing / unified_logger。
2c-v：enhanced_narrative_engine / knowledge_gap_researcher / reader_expectation_engine
（chapter_writing_planner 与 plot_progression_engine 实测为变体丙多工程键控 registry，按方案不迁）。
2c-vi：stock_backtest_engine / stock_anomaly_detector / stock_alert_system /
stock_capital_flow_analyzer / stock_data_quality_monitor / stock_multi_timeframe_analyzer。
2c-vii：resource_reuse_engine / shutdown_manager / engine_integration_manager /
project_reuse_manager / project_file_classifier / configurable_parameters。
2c-viii：character_voice_fingerprint / research_knowledge_bridge（ResearchKnowledgeStore +
ResearchKnowledgeBridge 两类）/ super_guardian。

- 迁移契约（RED）：继承 SingletonMixin、reset_instance + 旧名薄别名齐备。
- 行为等价（迁移前后均须成立）：构造即同一实例、__init__ 守卫恰跑一次、
  per-class 锁隔离、EventBus 类级解析兼容 _instance 槽、并发恰一。
- 2c-iii 语义专项：实例数据锁 shadow 无害、_instance_lock 类属性保留、
  callback 重入构造不死锁、getattr 守卫语义保留。
- 2c-iv 语义专项：unified_logger getattr 守卫、initialize() 双检幂等、
  uqp 守卫延后到 initialize() 的既有语义原样保留（_initialized=True 不在 __init__）。
"""
from __future__ import annotations

import threading

import pytest

from core.capability_degradation import CapabilityDegradationTracker
from core.capability_registry import CapabilityRegistry
from core.character_voice_fingerprint import CharacterVoiceFingerprint
from core.chinese_semantic_tokenizer import ChineseSemanticTokenizer
from core.configurable_parameters import ConfigurableParameters
from core.cross_domain_learning_bridge import CrossDomainLearningBridge
from core.cross_novel_learning_system import CrossNovelLearningSystem
from core.engine_integration_manager import EngineIntegrationManager
from core.enhanced_narrative_engine import EnhancedNarrativeEngine
from core.enhanced_self_healing import EnhancedSelfHealing
from core.event_bus import EventBus, _resolve_event_bus
from core.knowledge_gap_researcher import KnowledgeGapResearcher
from core.project_file_classifier import ProjectFileClassifier
from core.project_reuse_manager import ProjectReuseManager
from core.reader_expectation_engine import ReaderExpectationEngine
from core.resource_reuse_engine import ResourceReuseEngine
from core.research_knowledge_bridge import ResearchKnowledgeBridge, ResearchKnowledgeStore
from core.self_healing import SelfHealingEngine
from core.setting_evolution_engine import SettingEvolutionEngine
from core.setting_protection_guard import SettingProtectionGuard
from core.setting_version_tracker import SettingVersionTracker
from core.shutdown_manager import ShutdownManager
from core.singleton_mixin import SingletonMixin
from core.stock_alert_system import StockAlertSystem
from core.stock_anomaly_detector import StockAnomalyDetector
from core.stock_backtest_engine import StockBacktestEngine
from core.stock_capital_flow_analyzer import StockCapitalFlowAnalyzer
from core.stock_data_quality_monitor import StockDataQualityMonitor
from core.stock_multi_timeframe_analyzer import StockMultiTimeframeAnalyzer
from core.super_guardian import SuperGuardian
from core.unified_error_handler import UnifiedErrorHandler
from core.unified_logger import UnifiedLogger
from core.unified_quality_pipeline import UnifiedQualityPipeline
from core.user_constraint_ledger import UserConstraintLedger

MIGRATED = (
    CapabilityRegistry,
    EventBus,
    CrossNovelLearningSystem,
    CrossDomainLearningBridge,
    UnifiedErrorHandler,
    ChineseSemanticTokenizer,
    SettingVersionTracker,
    SettingEvolutionEngine,
    SettingProtectionGuard,
    UserConstraintLedger,
    CapabilityDegradationTracker,
    EnhancedSelfHealing,
    SelfHealingEngine,
    UnifiedLogger,
    UnifiedQualityPipeline,
    EnhancedNarrativeEngine,
    KnowledgeGapResearcher,
    ReaderExpectationEngine,
    StockBacktestEngine,
    StockAnomalyDetector,
    StockAlertSystem,
    StockCapitalFlowAnalyzer,
    StockDataQualityMonitor,
    StockMultiTimeframeAnalyzer,
    ResourceReuseEngine,
    ShutdownManager,
    EngineIntegrationManager,
    ProjectReuseManager,
    ProjectFileClassifier,
    ConfigurableParameters,
    CharacterVoiceFingerprint,
    ResearchKnowledgeStore,
    ResearchKnowledgeBridge,
    SuperGuardian,
)

# 实例数据锁站点（__init__ 内 self._lock = ... 与 Mixin 类锁同名但无害：实例属性 shadow 类属性，
# cls._lock 类查找不受实例属性影响 → 单例功能不变、实例方法 self._lock 语义不变）
INSTANCE_DATA_LOCK_SITES = (
    ChineseSemanticTokenizer,
    SettingVersionTracker,
    SettingProtectionGuard,
    UserConstraintLedger,
    CapabilityDegradationTracker,
    UnifiedQualityPipeline,
    ProjectFileClassifier,
)

# uqp 既有语义（迁移须原样保留）：__init__ 只置 _initialized=False，True 延后到 initialize()。
# 未 initialize() 前二次构造重跑 __init__ 属既有行为 → 共享幂等用例对其豁免，
# 由 test_uqp_init_guard_deferred_to_initialize / test_initialize_double_check_semantics 专项覆盖。
INIT_GUARD_DEFERRED_SITES = (UnifiedQualityPipeline,)


@pytest.fixture
def isolate():
    """快照/恢复全局单例槽：测试不污染其他用例的单例状态。"""
    saved = {c: c._instance for c in MIGRATED}
    yield
    for c, inst in saved.items():
        c._instance = inst


def _fresh(cls):
    """清空单例槽后构造（迁移前后均可用的等价手法，不依赖 reset_instance）。"""
    cls._instance = None
    return cls()


# ---------- 迁移契约（迁移前必须红） ----------


def test_mixin_inheritance_contract(isolate):
    for cls in MIGRATED:
        assert issubclass(cls, SingletonMixin), f"{cls.__name__} 未继承 SingletonMixin"
        assert cls._lock is not SingletonMixin._lock, f"{cls.__name__} 共享基类锁=并发串行化风险"


def test_reset_contract_with_legacy_alias(isolate):
    for cls in MIGRATED:
        _fresh(cls)
        cls.reset_instance()
        assert cls._instance is None
        cls.reset_instance_for_test()  # 旧名薄别名（删名=破坏调用方=禁止）
        assert cls._instance is None


# ---------- 行为等价（迁移前后均须成立） ----------


def test_construct_returns_same_instance(isolate):
    for cls in MIGRATED:
        a = _fresh(cls)
        assert cls() is a, f"{cls.__name__} 构造未返回同一实例"


def test_init_guard_runs_exactly_once(isolate):
    for cls in MIGRATED:
        if cls in INIT_GUARD_DEFERRED_SITES:
            continue  # uqp 守卫延后 initialize()，见专项用例
        a = _fresh(cls)
        snapshot = dict(vars(a))
        b = cls()
        assert b is a
        assert all(vars(b)[k] is v for k, v in snapshot.items()), (
            f"{cls.__name__}.__init__ 非幂等：重入重建了实例状态"
        )


def test_per_class_lock_isolation():
    locks = [c._lock for c in MIGRATED]
    assert len({id(lock) for lock in locks}) == len(locks), "迁移类之间共享锁"
    for cls in MIGRATED:
        assert cls._lock is not SingletonMixin._lock


def test_eventbus_class_level_resolution(isolate):
    inst = _resolve_event_bus(_fresh(EventBus))
    assert isinstance(inst, EventBus)
    assert inst is EventBus._instance
    assert _resolve_event_bus(inst) is inst


def test_concurrent_construct_one_instance(isolate):
    _fresh(EventBus)
    results: list[object] = []
    barrier = threading.Barrier(16)

    def _worker():
        barrier.wait()
        results.append(EventBus())

    threads = [threading.Thread(target=_worker) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 16
    assert all(r is results[0] for r in results), "并发构造产生多实例"


# ---------- 2c-iii 语义专项（迁移前后均须成立） ----------


def test_instance_data_lock_shadow_harmless(isolate):
    """实例数据锁 self._lock shadow Mixin 类锁名 = 无害（零行为变化）。"""
    for cls in INSTANCE_DATA_LOCK_SITES:
        inst = _fresh(cls)
        assert hasattr(inst, "_lock"), f"{cls.__name__} 实例数据锁丢失"
        assert vars(inst)["_lock"] is not cls._lock, (
            f"{cls.__name__} 实例数据锁与类锁同对象（shadow 变覆盖=语义变化）"
        )
        with vars(inst)["_lock"]:  # 实例方法语义不变：数据锁可获取
            pass
        with cls._lock:  # 单例功能不变：类锁可获取（reset_instance 依赖）
            pass


def test_setting_protection_guard_keeps_instance_lock_attr(isolate):
    """__init__ 互斥引用 self._instance_lock → 类属性 _instance_lock 必须保留（非单例样板）。"""
    assert hasattr(SettingProtectionGuard, "_instance_lock"), "_instance_lock 类属性被误删"
    assert hasattr(SettingProtectionGuard._instance_lock, "acquire")
    a = _fresh(SettingProtectionGuard)
    snapshot = dict(vars(a))
    b = SettingProtectionGuard()
    assert b is a
    assert all(vars(b)[k] is v for k, v in snapshot.items()), "_instance_lock 互斥语义下 __init__ 非幂等"


def test_setting_evolution_engine_reentrant_callback(isolate):
    """__init__ 锁块内 _log 触发 callback 重入构造本类 → 不得死锁（重入容忍语义）。"""
    _fresh(SettingEvolutionEngine)
    SettingEvolutionEngine.reset_instance()
    seen: list[str] = []

    def _cb(msg):
        seen.append(msg)
        SettingEvolutionEngine()  # 重入构造（等价 callback 内 get_setting_evolution_engine()）

    done = threading.Event()

    def _worker():
        SettingEvolutionEngine(log_callback=_cb)
        done.set()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=5)
    assert done.is_set(), "callback 重入构造死锁（RLock 重入容忍度丢失）"
    assert seen, "callback 未触发"


def test_user_constraint_ledger_getattr_guard(isolate):
    """getattr(self, "_initialized", False) 守卫语义保留：构造后守卫可判真、幂等。"""
    inst = _fresh(UserConstraintLedger)
    assert getattr(inst, "_initialized", False) is True
    snapshot = dict(vars(inst))
    assert UserConstraintLedger() is inst
    assert all(vars(inst)[k] is v for k, v in snapshot.items()), "getattr 守卫未挡住 __init__ 重建"


# ---------- 2c-iv 语义专项（迁移前后均须成立） ----------


def test_unified_logger_getattr_guard(isolate):
    """unified_logger getattr(self, "_initialized", False) 守卫语义保留：构造后守卫可判真、幂等。"""
    inst = _fresh(UnifiedLogger)
    assert getattr(inst, "_initialized", False) is True
    snapshot = dict(vars(inst))
    assert UnifiedLogger() is inst
    assert all(vars(inst)[k] is v for k, v in snapshot.items()), "getattr 守卫未挡住 __init__ 重建"


def test_initialize_double_check_semantics(isolate):
    """initialize() 双检语义保留：构造→initialize() 幂等、状态不重建、initialize 后构造被守卫拦住。"""
    for cls in (CapabilityDegradationTracker, UnifiedQualityPipeline):
        inst = _fresh(cls)
        assert inst.initialize() is True
        assert getattr(inst, "_initialized", False) is True
        snapshot = dict(vars(inst))
        assert inst.initialize() is True  # 双检命中：不重建状态
        assert all(vars(inst)[k] is v for k, v in snapshot.items()), f"{cls.__name__}.initialize() 非幂等"
        assert cls() is inst
        assert all(vars(inst)[k] is v for k, v in snapshot.items()), (
            f"{cls.__name__} initialize 后二次构造未被守卫拦住"
        )


def test_uqp_init_guard_deferred_to_initialize(isolate):
    """uqp 既有语义原样保留：__init__ 置 _initialized=False（True 延后 initialize()），
    未 initialize() 前二次构造重跑 __init__；initialize() 后守卫生效拦截。"""
    inst = _fresh(UnifiedQualityPipeline)
    assert getattr(inst, "_initialized", False) is False  # __init__ 不置 True（与 capability_degradation 区分）
    assert UnifiedQualityPipeline() is inst  # 单例语义不变
    inst.initialize()
    snapshot = dict(vars(inst))
    assert UnifiedQualityPipeline() is inst
    assert all(vars(inst)[k] is v for k, v in snapshot.items()), "initialize 后守卫失效：二次构造重建状态"
