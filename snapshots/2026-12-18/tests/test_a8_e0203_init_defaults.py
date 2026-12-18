"""A8 批 B3 · E0203 单例样板统一修法守卫。

验证 `self._initialized` 单例样板类均有类级默认值 `_initialized: bool = False`，
消除 pylint E0203（属性在 __init__ 之外定义）且零行为变化。
TARGETS 按子批逐步扩充（B3a 先 6 组，B3b-e 续加）。

口径说明（C1 批2c 单例样板族 DRY 提取后对账）：
`SingletonMixin` 子类的类级默认由混入基类单一事实源提供（方案 §三.3：A8 注释保留
在 Mixin 上），故本类 body 无声明时按基类解析；未迁移类仍须本类 body 声明。
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parent.parent / "core"

TARGETS = [
    ("capability_registry.py", "CapabilityRegistry"),
    ("character_voice_fingerprint.py", "CharacterVoiceFingerprint"),
    ("chinese_semantic_tokenizer.py", "ChineseSemanticTokenizer"),
    ("configurable_parameters.py", "ConfigurableParameters"),
    ("cross_domain_learning_bridge.py", "CrossDomainLearningBridge"),
    ("cross_module_coordinator.py", "CrossModuleCoordinator"),
    ("cross_novel_learning_system.py", "CrossNovelLearningSystem"),
    ("director_enhancement_engine.py", "DirectorEnhancementEngine"),
    ("enhanced_narrative_engine.py", "EnhancedNarrativeEngine"),
    ("enhanced_self_healing.py", "EnhancedSelfHealing"),
    ("event_bus.py", "EventBus"),
    ("health_monitor.py", "HealthMonitor"),
    ("knowledge_gap_researcher.py", "KnowledgeGapResearcher"),
    ("outline_enhancement_engine.py", "OutlineEnhancementOrchestrator"),
    ("project_file_classifier.py", "ProjectFileClassifier"),
    ("reader_expectation_engine.py", "ReaderExpectationEngine"),
    ("research_knowledge_bridge.py", "ResearchKnowledgeStore"),
    ("research_knowledge_bridge.py", "ResearchKnowledgeBridge"),
    ("self_healing.py", "SelfHealingEngine"),
    ("setting_evolution_engine.py", "SettingEvolutionEngine"),
    ("setting_protection_guard.py", "SettingProtectionGuard"),
    ("setting_version_tracker.py", "SettingVersionTracker"),
    ("stock_data_quality_monitor.py", "StockDataQualityMonitor"),
    ("stock_multi_timeframe_analyzer.py", "StockMultiTimeframeAnalyzer"),
    ("stock_sector_rotation_analyzer.py", "StockSectorRotationAnalyzer"),
    ("super_guardian.py", "SuperGuardian"),
    ("writing_intelligence_hub.py", "WritingIntelligenceHub"),
]


def _class_node(filename: str, cls_name: str) -> ast.ClassDef:
    tree = ast.parse((CORE / filename).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            return node
    raise AssertionError(f"{filename} 中找不到类 {cls_name}")


def _class_level_initialized(cls: ast.ClassDef) -> list:
    found = []
    for node in cls.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "_initialized"
        ):
            found.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "_initialized" for t in node.targets
        ):
            found.append(node)
    return found


MIXIN_FILE = "singleton_mixin.py"
MIXIN_CLASS = "SingletonMixin"


def _inherits_singleton_mixin(cls: ast.ClassDef) -> bool:
    for base in cls.bases:
        name = base.id if isinstance(base, ast.Name) else getattr(base, "attr", None)
        if name == MIXIN_CLASS:
            return True
    return False


def _resolve_class_level_initialized(cls: ast.ClassDef) -> tuple[list, str]:
    """解析类级 _initialized 默认值：本类 body 优先；迁移到 SingletonMixin 的类，
    默认值由混入基类单一事实源提供（方案 C1批2c §三.3）。返回 (默认值节点列表, 来源)。"""
    direct = _class_level_initialized(cls)
    if direct:
        return direct, "本类"
    if _inherits_singleton_mixin(cls):
        return (
            _class_level_initialized(_class_node(MIXIN_FILE, MIXIN_CLASS)),
            f"{MIXIN_CLASS}({MIXIN_FILE})",
        )
    return direct, "无（未迁移且本类无声明）"


@pytest.mark.parametrize(
    "filename,cls_name", TARGETS, ids=[f"{f}:{c}" for f, c in TARGETS]
)
def test_class_level_initialized_default(filename: str, cls_name: str):
    cls = _class_node(filename, cls_name)
    defaults, source = _resolve_class_level_initialized(cls)
    assert len(defaults) == 1, (
        f"{filename}:{cls_name} 应恰有 1 处类级 _initialized 默认值"
        f"（来源：{source}），实际 {len(defaults)} 处"
    )
    value = defaults[0].value
    assert isinstance(value, ast.Constant) and value.value is False, (
        f"{filename}:{cls_name} 类级 _initialized 默认值应为 False，"
        f"实际 {ast.dump(value)}"
    )
