"""
筱溪核心模块包 - 极限增强版 1.39.01
=====================================
版本号格式：MAJOR.FEATURE.AUTO_UPGRADE[.PATCH][.SUBSYSTEM.SUB_VER]
  1.39.01 = 大版本1 + 第39次功能迭代 + 筱溪第1次自升级

架构原则：
1. 分层设计 - 每层职责单一，接口清晰
2. 插件化扩展 - 核心稳定，功能可插拔
3. 防御式编程 - 优雅降级，不崩溃
4. 可观测性 - 全链路日志、指标、追踪
5. 向后兼容 - 不破坏原有API和行为（自动识别旧版V3.x.y格式）
6. 事件驱动 - 松耦合组件通信
7. 智能治理 - 自适应资源管理和故障恢复
8. 语义化版本 - 多级版本号，模块独立演进，子系统可扩展

新增增强模块（1.31.00 - 系统治理/写作智能层）：
- writing_intelligence_hub: 写作智能中枢
- enhanced_prompt_engine: 增强Prompt工程系统
- cross_novel_learning_system: 跨作品学习系统
- enhanced_narrative_engine: 增强叙事引擎

新增增强模块（1.32.00 - 写作增强层）：
- multi_pass_generation_engine: 多遍生成引擎
- style_transfer_engine: 风格迁移引擎
- deep_context_awareness: 深度上下文感知
- writing_collaboration_layer: 写作协同增强层

新增增强模块（1.33.00 - 极限增强层）：
- generation_core_enhancer: 生成核心增强器
- predictive_quality_system: 预测性质检系统
- intelligent_orchestrator: 智能编排系统

新增增强模块（1.34.00 - 内容质量层）：
- writing_technique_injector: 写作技巧注入系统（10种专业技巧）
- character_voice_system: 角色声音系统（声音指纹+一致性检查）
- scene_architecture_engine: 场景架构引擎（8种场景类型+节拍设计）
- emotional_resonance_engine: 情感共鸣引擎（13种情感+锚点设计）
- prompt_depth_engineering: Prompt深度工程（角色扮演+指令强化+负面示例）
- content_quality_unifier: 内容质量统一入口

新增增强模块（1.35.00 - 深度增强层）：
- prompt_architecture_engine: Prompt架构重构引擎（分层架构+Token预算+智能压缩）
- generation_hook_engine: 生成Hook引擎（8个挂载点+5个内置Hook）
- literary_depth_engine: 文学深度引擎（12种修辞+50个意象+四层叙事）
- v35_ultimate_enhancer: 1.35.00统一入口（10-Phase管线）

新增增强模块（1.36.00 - 智能自适应层）：
- intelligent_context_analyzer: 智能上下文分析引擎（替代关键词匹配）
- adaptive_trigger_system: 自适应触发决策系统（替代固定映射）
- writing_learning_interface: 写作学习接口（用户驱动技巧进化）
- v36_ultimate_enhancer: 1.36.00统一入口（12-Phase管线）

新增增强模块（1.37.00 - 深度集成层）：
- narrative_coherence_engine: 叙事连贯性引擎（跨章节一致性保障）
- reader_experience_optimizer: 读者体验优化器（可读性+节奏+钩子）
- dynamic_style_evolution: 动态风格进化引擎（风格自然演变）
- v37_ultimate_enhancer: 1.37.00统一入口（15-Phase管线+桥接修复）

新增增强模块（1.38.00 - 版本管理层）：
- version_registry: 版本注册中心（统一版本信息管理+变更日志）
- version_sync: 版本同步验证器（自动验证和同步模块版本）
- semantic_version: 语义化版本引擎（多级版本号解析/比较/生成）

新增增强模块（1.38.01 - 公共基础设施层）：
- text_utils: 公共文本工具函数（中文字数统计/句子分割/数值限制等）
- log_bridge: 统一日志桥接（回调模式与标准logging无缝共存）
- base_ultimate_enhancer: 增强器公共基类（V35/V36/V37共享基础设施）

新增增强模块（1.39.01 - 系统更新层）：
- 版本号统一迁移：6个17.0.0旧格式模块迁移至语义化格式1.39.01
  (plot_progression_engine, genre_awareness, writing_constants,
   setting_ledger_manager, dynamic_genre_adapter, reader_expectation_engine)
- chapter_generator线程安全重构：threading.local实现task_plan线程隔离
- 依赖管理增强：启动器集成自动依赖检查与安装
- ollama_service增强：服务发现优化与自动模型拉取
- enhanced_event_bus完善：pending_events处理保障事件不丢失
"""


__version__ = "1.39.04"
__author__ = "筱溪开发团队"
__date__ = "2026-08-17"
__layer__ = "v39"
__status__ = "stable"
__version__ = "1.39.04"

# ==============================================================================
# 即时导入（eager imports）— 启动流程直接依赖的核心模块
# ==============================================================================

# ----- 1.31.00 系统治理层 -----
from core.base_ultimate_enhancer import (
    BaseUltimateEnhancer,
)
from core.capability_registry import (
    Capability,
    CapabilityInfo,
    CapabilityPriority,
    CapabilityRegistry,
    CapabilityStatus,
    get_capability_registry,
    global_registry,
)
from core.event_bus import (
    Event,
    EventBus,
    EventPriority,
    EventType,
    get_event_bus,
    global_event_bus,
    publish_event,
    subscribe_event,
)
from core.health_monitor import (
    HealthCheckResult,
    HealthCheckType,
    HealthMonitor,
    HealthStatus,
    get_health_monitor,
    global_health_monitor,
)
from core.hotkey_manager import HotkeyManager
from core.log_bridge import (
    configure_project_logging,
    create_default_callback,
    get_logger,
    make_log_callback,
)
from core.resource_governor import (
    ResourceAllocation,
    ResourceGovernor,
    ResourceLimitPolicy,
    ResourceQuota,
    ResourceType,
    get_resource_governor,
    global_resource_governor,
    with_concurrency_limit,
    with_resource_limit,
)
from core.resource_lifecycle import ResourceLifecycleManager
from core.self_healing import (
    RecoveryAction,
    RecoveryResult,
    RecoveryStrategy,
    SelfHealingEngine,
    get_self_healing_engine,
    global_self_healing_engine,
)
from core.semantic_version import (
    SemanticVersion,
    SubsystemExtension,
    VersionGenerator,
    VersionRange,
    convert_old_version,
    create_version,
    current_system_version,
    is_new_format,
    is_old_format,
    normalize_version,
    parse_version,
    version_to_string,
)

# ----- 其他即时导入 -----
from core.smart_disk_cache import SmartDiskCache

# ----- 1.38.01 公共基础设施层 -----
from core.text_utils import (
    calculate_text_statistics,
    clamp,
    count_chinese_chars,
    safe_divide,
    split_paragraphs,
    split_sentences,
)

# ----- 1.38.00 版本管理层 -----
from core.version_registry import (
    SYSTEM_NAME,
    SYSTEM_VERSION,
    ChangelogEntry,
    ModuleVersionInfo,
    VersionLayer,
    VersionRegistry,
    check_compatibility,
    generate_update_notice,
    generate_version_report,
    get_changelog,
    get_module_version,
    get_system_version,
    get_version_registry,
)
from core.version_sync import (
    VersionSynchronizer,
    generate_new_module_guide,
    generate_update_checklist,
    get_version_synchronizer,
    verify_and_sync,
)

# ==============================================================================
# 懒加载映射（lazy imports）— 写作/增强层，按需导入
# 映射格式：symbol_name -> (module_path, attribute_name_in_module)
# ==============================================================================

_LAZY_IMPORT_MAP = {
    # ---- 1.31.00 写作智能层 ----
    "WritingIntelligenceHub": ("core.writing_intelligence_hub", "WritingIntelligenceHub"),
    "WritingPhase": ("core.writing_intelligence_hub", "WritingPhase"),
    "WritingStrategy": ("core.writing_intelligence_hub", "WritingStrategy"),
    "EnhancementLevel": ("core.writing_intelligence_hub", "EnhancementLevel"),
    "get_writing_intelligence_hub": ("core.writing_intelligence_hub", "get_writing_intelligence_hub"),
    "global_writing_hub": ("core.writing_intelligence_hub", "global_writing_hub"),
    "CrossNovelLearningSystem": ("core.cross_novel_learning_system", "CrossNovelLearningSystem"),
    "StyleDimension": ("core.cross_novel_learning_system", "StyleDimension"),
    "LearningMode": ("core.cross_novel_learning_system", "LearningMode"),
    "ExperienceType": ("core.cross_novel_learning_system", "ExperienceType"),
    "CrossNovelExperience": ("core.cross_novel_learning_system", "CrossNovelExperience"),
    "UserPreference": ("core.cross_novel_learning_system", "UserPreference"),
    "get_cross_novel_learning_system": ("core.cross_novel_learning_system", "get_cross_novel_learning_system"),
    "global_cross_novel_learning": ("core.cross_novel_learning_system", "global_cross_novel_learning"),
    "EnhancedNarrativeEngine": ("core.enhanced_narrative_engine", "EnhancedNarrativeEngine"),
    "NarrativePhase": ("core.enhanced_narrative_engine", "NarrativePhase"),
    "ConflictType": ("core.enhanced_narrative_engine", "ConflictType"),
    "EmotionalArcPoint": ("core.enhanced_narrative_engine", "EmotionalArcPoint"),
    "ConflictArc": ("core.enhanced_narrative_engine", "ConflictArc"),
    "ReaderEngagementPoint": ("core.enhanced_narrative_engine", "ReaderEngagementPoint"),
    "ForeshadowingSeed": ("core.enhanced_narrative_engine", "ForeshadowingSeed"),
    "NarrativeSuggestion": ("core.enhanced_narrative_engine", "NarrativeSuggestion"),
    "get_enhanced_narrative_engine": ("core.enhanced_narrative_engine", "get_enhanced_narrative_engine"),
    "global_narrative_engine": ("core.enhanced_narrative_engine", "global_narrative_engine"),

    # ---- 1.32.00 写作增强层 ----
    "MultiPassGenerationEngine": ("core.multi_pass_generation_engine", "MultiPassGenerationEngine"),
    "create_multi_pass_engine": ("core.multi_pass_generation_engine", "create_multi_pass_engine"),
    "StyleTransferEngine": ("core.style_transfer_engine", "StyleTransferEngine"),
    "StyleAnalyzer": ("core.style_transfer_engine", "StyleAnalyzer"),
    "StyleFingerprint": ("core.style_transfer_engine", "StyleFingerprint"),
    "extract_style_from_chapters": ("core.style_transfer_engine", "extract_style_from_chapters"),
    "generate_style_injection_prompt": ("core.style_transfer_engine", "generate_style_injection_prompt"),
    "DeepContextAwareness": ("core.deep_context_awareness", "DeepContextAwareness"),
    "SmartContextCompressor": ("core.deep_context_awareness", "SmartContextCompressor"),
    "CrossChapterMemory": ("core.deep_context_awareness", "CrossChapterMemory"),
    "AntiHallucinationGuard": ("core.deep_context_awareness", "AntiHallucinationGuard"),
    "ContextFragment": ("core.deep_context_awareness", "ContextFragment"),
    "WritingCollaborationLayer": ("core.writing_collaboration_layer", "WritingCollaborationLayer"),
    "CollaborationMode": ("core.writing_collaboration_layer", "CollaborationMode"),
    "CollaborationConfig": ("core.writing_collaboration_layer", "CollaborationConfig"),
    "GenerationSession": ("core.writing_collaboration_layer", "GenerationSession"),
    "ModuleOrchestrator": ("core.writing_collaboration_layer", "ModuleOrchestrator"),
    "FeedbackLoop": ("core.writing_collaboration_layer", "FeedbackLoop"),
    "AdaptiveStrategy": ("core.writing_collaboration_layer", "AdaptiveStrategy"),
    "create_collaboration_layer": ("core.writing_collaboration_layer", "create_collaboration_layer"),

    # ---- 1.33.00 极限增强层 ----
    "GenerationCoreEnhancer": ("core.generation_core_enhancer", "GenerationCoreEnhancer"),
    "create_core_enhancer": ("core.generation_core_enhancer", "create_core_enhancer"),
    "PredictiveQualitySystem": ("core.predictive_quality_system", "PredictiveQualitySystem"),
    "QualityDimension": ("core.predictive_quality_system", "QualityDimension"),
    "QualityChecks": ("core.predictive_quality_system", "QualityChecks"),
    "create_predictive_quality_system": ("core.predictive_quality_system", "create_predictive_quality_system"),
    "IntelligentOrchestrator": ("core.intelligent_orchestrator", "IntelligentOrchestrator"),
    "create_intelligent_orchestrator": ("core.intelligent_orchestrator", "create_intelligent_orchestrator"),
    "UltimateWritingEnhancer": ("core.ultimate_writing_enhancer", "UltimateWritingEnhancer"),
    "create_ultimate_enhancer": ("core.ultimate_writing_enhancer", "create_ultimate_enhancer"),

    # ---- 1.34.00 内容质量层 ----
    "WritingTechniqueLibrary": ("core.writing_technique_injector", "WritingTechniqueLibrary"),
    "WritingTechnique": ("core.writing_technique_injector", "WritingTechnique"),
    "TechniqueCategory": ("core.writing_technique_injector", "TechniqueCategory"),
    "create_technique_library": ("core.writing_technique_injector", "create_technique_library"),
    "inject_writing_techniques": ("core.writing_technique_injector", "inject_writing_techniques"),
    "CharacterVoiceSystem": ("core.character_voice_system", "CharacterVoiceSystem"),
    "CharacterVoice": ("core.character_voice_system", "CharacterVoice"),
    "create_character_voice_system": ("core.character_voice_system", "create_character_voice_system"),
    "SceneArchitectureEngine": ("core.scene_architecture_engine", "SceneArchitectureEngine"),
    "SceneType": ("core.scene_architecture_engine", "SceneType"),
    "SceneBeat": ("core.scene_architecture_engine", "SceneBeat"),
    "create_scene_architecture_engine": ("core.scene_architecture_engine", "create_scene_architecture_engine"),
    "EmotionalResonanceEngine": ("core.emotional_resonance_engine", "EmotionalResonanceEngine"),
    "EmotionType": ("core.emotional_resonance_engine", "EmotionType"),
    "EmotionalAnchor": ("core.emotional_resonance_engine", "EmotionalAnchor"),
    "create_emotional_resonance_engine": ("core.emotional_resonance_engine", "create_emotional_resonance_engine"),
    "PromptDepthEngine": ("core.prompt_depth_engineering", "PromptDepthEngine"),
    "create_prompt_depth_engine": ("core.prompt_depth_engineering", "create_prompt_depth_engine"),
    "enhance_generation_prompt": ("core.prompt_depth_engineering", "enhance_generation_prompt"),
    "ContentQualityUnifier": ("core.content_quality_unifier", "ContentQualityUnifier"),
    "EnhancementResult": ("core.content_quality_unifier", "EnhancementResult"),
    "PipelineResult": ("core.content_quality_unifier", "PipelineResult"),
    "create_content_quality_unifier": ("core.content_quality_unifier", "create_content_quality_unifier"),

    # ---- 1.35.00 深度增强层 ----
    "PromptArchitecture": ("core.prompt_architecture_engine", "PromptArchitecture"),
    "PromptBlock": ("core.prompt_architecture_engine", "PromptBlock"),
    "PromptBlockBuilder": ("core.prompt_architecture_engine", "PromptBlockBuilder"),
    "BlockCategory": ("core.prompt_architecture_engine", "BlockCategory"),
    "PositionPreference": ("core.prompt_architecture_engine", "PositionPreference"),
    "TokenEstimator": ("core.prompt_architecture_engine", "TokenEstimator"),
    "create_prompt_architecture": ("core.prompt_architecture_engine", "create_prompt_architecture"),
    "create_chapter_prompt_architecture": ("core.prompt_architecture_engine", "create_chapter_prompt_architecture"),
    "GenerationHookEngine": ("core.generation_hook_engine", "GenerationHookEngine"),
    "GenerationHook": ("core.generation_hook_engine", "GenerationHook"),
    "HookPoint": ("core.generation_hook_engine", "HookPoint"),
    "HookContext": ("core.generation_hook_engine", "HookContext"),
    "HookExecutionStatus": ("core.generation_hook_engine", "HookExecutionStatus"),
    "SystemPromptEnhancerHook": ("core.generation_hook_engine", "SystemPromptEnhancerHook"),
    "PreGenerationTechniqueHook": ("core.generation_hook_engine", "PreGenerationTechniqueHook"),
    "PostGenerationStyleHook": ("core.generation_hook_engine", "PostGenerationStyleHook"),
    "EnhancedShowDontTellHook": ("core.generation_hook_engine", "EnhancedShowDontTellHook"),
    "InpaintingGuidanceHook": ("core.generation_hook_engine", "InpaintingGuidanceHook"),
    "get_generation_hook_engine": ("core.generation_hook_engine", "get_generation_hook_engine"),
    "create_hook_engine_with_defaults": ("core.generation_hook_engine", "create_hook_engine_with_defaults"),
    "LiteraryDepthEngine": ("core.literary_depth_engine", "LiteraryDepthEngine"),
    "LiteraryDevice": ("core.literary_depth_engine", "LiteraryDevice"),
    "ImageryItem": ("core.literary_depth_engine", "ImageryItem"),
    "ImageryLibrary": ("core.literary_depth_engine", "ImageryLibrary"),
    "NarrativeLayer": ("core.literary_depth_engine", "NarrativeLayer"),
    "DepthAnalysisResult": ("core.literary_depth_engine", "DepthAnalysisResult"),
    "TextureCheckResult": ("core.literary_depth_engine", "TextureCheckResult"),
    "create_literary_depth_engine": ("core.literary_depth_engine", "create_literary_depth_engine"),
    "get_literary_depth_engine": ("core.literary_depth_engine", "get_literary_depth_engine"),
    "quick_depth_analysis": ("core.literary_depth_engine", "quick_depth_analysis"),
    "quick_texture_check": ("core.literary_depth_engine", "quick_texture_check"),
    "quick_inject_devices": ("core.literary_depth_engine", "quick_inject_devices"),
    "quick_imagery_suggestion": ("core.literary_depth_engine", "quick_imagery_suggestion"),
    "V35UltimateEnhancer": ("core.v35_ultimate_enhancer", "V35UltimateEnhancer"),
    "create_v35_enhancer": ("core.v35_ultimate_enhancer", "create_v35_enhancer"),

    # ---- 1.36.00 智能自适应层 ----
    # 注意: create_intelligent_context_analyzer 实际映射到模块内的 get_analyzer
    "IntelligentContextAnalyzer": ("core.intelligent_context_analyzer", "IntelligentContextAnalyzer"),
    "SemanticProfile": ("core.intelligent_context_analyzer", "SemanticProfile"),
    "SemanticFeatureExtractor": ("core.intelligent_context_analyzer", "SemanticFeatureExtractor"),
    "WritingNeedsClassifier": ("core.intelligent_context_analyzer", "WritingNeedsClassifier"),
    "create_intelligent_context_analyzer": ("core.intelligent_context_analyzer", "get_analyzer"),
    "AdaptiveTriggerSystem": ("core.adaptive_trigger_system", "AdaptiveTriggerSystem"),
    "TechniqueDecision": ("core.adaptive_trigger_system", "TechniqueDecision"),
    "TriggerPlan": ("core.adaptive_trigger_system", "TriggerPlan"),
    "WritingTechniqueDef": ("core.adaptive_trigger_system", "WritingTechniqueDef"),
    "GenerationHistory": ("core.adaptive_trigger_system", "GenerationHistory"),
    "ChapterRecord": ("core.adaptive_trigger_system", "ChapterRecord"),
    "create_adaptive_trigger_system": ("core.adaptive_trigger_system", "create_adaptive_trigger_system"),
    "WritingLearningInterface": ("core.writing_learning_interface", "WritingLearningInterface"),
    "LearnedTechnique": ("core.writing_learning_interface", "LearnedTechnique"),
    "LearningRequest": ("core.writing_learning_interface", "LearningRequest"),
    "UserRequestParser": ("core.writing_learning_interface", "UserRequestParser"),
    "V36UltimateEnhancer": ("core.v36_ultimate_enhancer", "V36UltimateEnhancer"),
    "create_v36_enhancer": ("core.v36_ultimate_enhancer", "create_v36_enhancer"),

    # ---- 1.37.00 深度集成层 ----
    "NarrativeCoherenceEngine": ("core.narrative_coherence_engine", "NarrativeCoherenceEngine"),
    "ChapterFingerprint": ("core.narrative_coherence_engine", "ChapterFingerprint"),
    "CoherenceCheckResult": ("core.narrative_coherence_engine", "CoherenceCheckResult"),
    "CoherenceDimension": ("core.narrative_coherence_engine", "CoherenceDimension"),
    "CoherenceRules": ("core.narrative_coherence_engine", "CoherenceRules"),
    "create_narrative_coherence_engine": ("core.narrative_coherence_engine", "create_narrative_coherence_engine"),
    "ReaderExperienceOptimizer": ("core.reader_experience_optimizer", "ReaderExperienceOptimizer"),
    "ReadabilityMetrics": ("core.reader_experience_optimizer", "ReadabilityMetrics"),
    "OptimizationSuggestion": ("core.reader_experience_optimizer", "OptimizationSuggestion"),
    "create_reader_experience_optimizer": ("core.reader_experience_optimizer", "create_reader_experience_optimizer"),
    "DynamicStyleEvolution": ("core.dynamic_style_evolution", "DynamicStyleEvolution"),
    "StyleState": ("core.dynamic_style_evolution", "StyleState"),
    "StyleEvolutionDirective": ("core.dynamic_style_evolution", "StyleEvolutionDirective"),
    "create_dynamic_style_evolution": ("core.dynamic_style_evolution", "create_dynamic_style_evolution"),
    "V37UltimateEnhancer": ("core.v37_ultimate_enhancer", "V37UltimateEnhancer"),
    "create_v37_enhancer": ("core.v37_ultimate_enhancer", "create_v37_enhancer"),
}


def __getattr__(name: str):
    """模块级懒加载：首次访问写作/增强层符号时按需导入。

    这是 Python 3.7+ 的标准懒加载模式（PEP 562）。
    只影响 ``from core import SomeSymbol`` 的行为，不影响
    ``from core.specific_module import SomeSymbol`` 的直接导入。

    首次访问时导入对应模块，并将结果缓存到当前模块命名空间，
    后续访问直接从 globals() 返回，不再触发 __getattr__。
    """
    lazy_info = _LAZY_IMPORT_MAP.get(name)
    if lazy_info:
        module_path, attr_name = lazy_info
        import importlib
        mod = importlib.import_module(module_path)
        value = getattr(mod, attr_name)
        # 缓存到当前模块的命名空间，后续访问不再触发 __getattr__
        globals()[name] = value
        return value
    # 模块名懒加载分支：__all__ 中的子模块名（如 core.config）在此解析，
    # 保证 from core import * / getattr(core, <模块名>) 不再触发 AttributeError。
    if name.isidentifier() and not name.startswith("_"):
        import importlib
        import importlib.util
        try:
            spec = importlib.util.find_spec(f"{__name__}.{name}")
        except (ImportError, ValueError):
            spec = None
        if spec is not None:
            mod = importlib.import_module(f"{__name__}.{name}")
            globals()[name] = mod
            return mod
    msg = f"module 'core' has no attribute '{name}'"
    raise AttributeError(msg)


def __dir__():
    """支持 dir(core) 和 from core import * 时发现懒加载符号。"""
    # 合并即时导入的属性 + 懒加载的符号名 + __all__ 公开名（含子模块名）
    eager_keys = sorted(k for k in globals() if not k.startswith("_"))
    lazy_keys = sorted(_LAZY_IMPORT_MAP.keys())
    all_keys = sorted(__all__) if "__all__" in globals() else []
    return sorted(set(eager_keys + lazy_keys + all_keys))


__all__ = [
    "SYSTEM_NAME",
    "BaseUltimateEnhancer",
    "Capability",
    "CapabilityInfo",
    "CapabilityPriority",
    "CapabilityRegistry",
    "CapabilityStatus",
    "ChangelogEntry",
    "Event",
    "EventBus",
    "EventPriority",
    "EventType",
    "HealthCheckResult",
    "HealthCheckType",
    "HealthMonitor",
    "HealthStatus",
    "HotkeyManager",
    "ModuleVersionInfo",
    "RecoveryAction",
    "RecoveryResult",
    "RecoveryStrategy",
    "ResourceAllocation",
    "ResourceGovernor",
    "ResourceLifecycleManager",
    "ResourceLimitPolicy",
    "ResourceQuota",
    "ResourceType",
    "SelfHealingEngine",
    "SemanticVersion",
    "SmartDiskCache",
    "SubsystemExtension",
    "VersionGenerator",
    "VersionLayer",
    "VersionRange",
    "VersionRegistry",
    "VersionSynchronizer",
    "adaptive_trigger_system",
    "base_ultimate_enhancer",
    "calculate_text_statistics",
    "capability_registry",
    "character_voice_system",
    "check_compatibility",
    "clamp",
    # 基础核心（原有）
    "config",
    "configure_project_logging",
    "content_quality_unifier",
    "convert_old_version",
    "count_chinese_chars",
    "create_default_callback",
    "create_version",
    "cross_novel_learning_system",
    "current_system_version",
    "deep_context_awareness",
    "dynamic_style_evolution",
    "emotional_resonance_engine",
    "enhanced_narrative_engine",
    # 系统治理层（新增 1.31.00）
    "event_bus",
    "generate_new_module_guide",
    "generate_update_checklist",
    # 极限增强层（新增 1.33.00）— 懒加载
    "generation_core_enhancer",
    "generation_hook_engine",
    "get_capability_registry",
    "get_changelog",
    "get_event_bus",
    "get_health_monitor",
    "get_logger",
    "get_module_version",
    "get_resource_governor",
    "get_self_healing_engine",
    "get_system_version",
    "global_event_bus",
    "global_health_monitor",
    "global_registry",
    "global_resource_governor",
    "global_self_healing_engine",
    "health_monitor",
    # 智能自适应层（新增 1.36.00）— 懒加载
    "intelligent_context_analyzer",
    "intelligent_orchestrator",
    "is_new_format",
    "is_old_format",
    "literary_depth_engine",
    "log_bridge",
    "make_log_callback",
    # 写作增强层（新增 1.32.00）— 懒加载
    "multi_pass_generation_engine",
    # 深度集成层（新增 1.37.00）— 懒加载
    "narrative_coherence_engine",
    "normalize_version",
    "parse_version",
    "predictive_quality_system",
    # 深度增强层（新增 1.35.00）— 懒加载
    "prompt_architecture_engine",
    "prompt_depth_engineering",
    "publish_event",
    "reader_experience_optimizer",
    "resource_governor",
    "safe_divide",
    "safe_exceptions",
    "scene_architecture_engine",
    "self_healing",
    "semantic_version",
    "split_paragraphs",
    "split_sentences",
    "style_transfer_engine",
    "subscribe_event",
    # 公共基础设施层（新增 1.38.01）
    "text_utils",
    "ultimate_writing_enhancer",
    "v35_ultimate_enhancer",
    "v36_ultimate_enhancer",
    "v37_ultimate_enhancer",
    "verify_and_sync",
    # 版本管理层（新增 1.38.00）
    "version_registry",
    "version_sync",
    "version_to_string",
    "with_concurrency_limit",
    "with_resource_limit",
    "writing_collaboration_layer",
    # 写作智能层（新增 1.31.00）— 懒加载
    "writing_intelligence_hub",
    "writing_learning_interface",
    # 内容质量层（新增 1.34.00）— 懒加载
    "writing_technique_injector",

]

# ==============================================================================
# 版本展示功能 - 1.38.01
# ==============================================================================

def show_version_banner() -> str:
    """
    显示系统版本横幅。

    Returns:
        格式化的版本横幅字符串，包含系统版本、各层级模块数量和一致性状态。
    """
    sync = get_version_synchronizer()
    return sync.generate_version_banner()


def show_version_report() -> str:
    """
    显示完整版本报告。

    Returns:
        包含所有模块详细版本信息的报告字符串。
    """
    return generate_version_report()


def show_update_notice() -> str:
    """
    显示更新提示。

    Returns:
        最新版本的更新内容和各模块提示信息。
    """
    return generate_update_notice()


def show_consistency_report() -> str:
    """
    显示版本一致性报告（含维护提示）。

    Returns:
        文件版本标记与中央注册中心的对比报告，包含详细的维护指南。
    """
    sync = get_version_synchronizer()
    return sync.generate_consistency_report()


def show_maintenance_guide() -> str:
    """
    显示版本维护指南。

    当版本不一致时，此函数会输出详细的修复步骤。

    Returns:
        维护指南字符串
    """
    sync = get_version_synchronizer()
    result = sync.verify_consistency(include_special=True)
    return result.get("maintenance_guide", "所有模块版本一致，无需维护。")


def quick_version_check() -> dict:
    """
    快速版本检查——返回结构化的版本概览。

    Returns:
        {
            "system_version": str,
            "total_modules": int,
            "layers": dict,
            "consistent": bool,
            "issues_count": int,
        }
    """
    registry = get_version_registry()
    sync = get_version_synchronizer()
    verify = sync.verify_consistency(include_special=True)

    # 统计各层级
    layer_stats = {}
    for info in registry.get_all_modules().values():
        layer_key = info.layer.value
        if layer_key not in layer_stats:
            layer_stats[layer_key] = {"count": 0, "version": info.version}
        layer_stats[layer_key]["count"] += 1

    # 统计问题数
    issues_count = (
        len(verify.get("mismatches", []))
        + len(verify.get("missing_from_registry", []))
        + len(verify.get("missing_from_files", []))
        + len(verify.get("version_format_issues", []))
    )

    return {
        "system_version": SYSTEM_VERSION,
        "total_modules": len(registry.get_all_modules()),
        "layers": layer_stats,
        "consistent": verify.get("consistent", False),
        "issues_count": issues_count,
    }


# ==============================================================================
# 启动时版本校验钩子 - 1.38.01
# ==============================================================================

def _auto_fix_version_issues(sync, verify_result: dict) -> int:
    """自动修复版本不一致问题（V3: 自动修复辅助函数）。
    
    以源文件的 __version__ 为准，更新 version_data.json：
    1. 版本不匹配（mismatches）：更新 JSON 中的版本号为源文件版本
    2. 缺少注册（missing_from_registry）：在 JSON 中添加新模块条目
    3. 修复后写入 version_data.json 并重建版本注册表全局单例
    
    Args:
        sync: VersionSynchronizer 实例，用于扫描模块版本
        verify_result: verify_consistency() 返回的校验结果字典
    
    Returns:
        修复的问题数量（int）
    """
    import json
    from pathlib import Path

    from core.semantic_version import normalize_version as _sv_normalize
    
    # 定位 version_data.json 文件路径（与 __init__.py 同级目录）
    _vdata_path = Path(__file__).parent / "version_data.json"
    if not _vdata_path.exists():
        return 0
    
    fixed_count = 0
    with contextlib.suppress(Exception):
        with open(_vdata_path, encoding="utf-8") as f:
            vdata = json.load(f)
        
        # 确保存在 modules 键
        modules = vdata.setdefault("modules", {})
        
        # 重新扫描获取最新源文件版本（确保拿到实时数据）
        scan = sync.scan_all_modules(include_special=False)
        
        # ---- 处理版本不匹配（mismatches）----
        # 以源文件版本为准，覆盖 JSON 中的旧版本号
        for item in verify_result.get("mismatches", []):
            if not isinstance(item, dict):
                continue
            module_id = item.get("module_id")
            file_info = scan.get(module_id, {})
            file_version = file_info.get("version")
            if not file_version:
                continue
            
            # 标准化版本号格式（统一为新语义化格式）
            normalized_ver = _sv_normalize(file_version)
            
            if module_id in modules:
                old_ver = modules[module_id].get("version", "")
                if normalized_ver != old_ver:
                    modules[module_id]["version"] = normalized_ver
                    # 记录修复元信息
                    modules[module_id]["update_date"] = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
                    modules[module_id]["update_reason"] = f"自动修复：源文件版本 {normalized_ver} 覆盖旧注册 {old_ver}"
                    fixed_count += 1
        
        # ---- 处理缺少注册（missing_from_registry）----
        # 以源文件版本为准，在 JSON 中添加新模块条目
        for item in verify_result.get("missing_from_registry", []):
            if not isinstance(item, dict):
                continue
            module_id = item.get("module_id")
            file_info = scan.get(module_id, {})
            file_version = file_info.get("version")
            # layer 归一化为 VersionLayer 合法枚举值——源文件缺 __layer__ 时
            # scan 返回 None，dict.get(key, default) 对「键存在值 None」失防，
            # 曾写出 "layer": null 连累读端整个注册表解析失败。
            # 与 version_registry._normalize_layer 保持同一契约（写读对称）。
            file_layer = file_info.get("layer") or "core"
            if file_layer == "unknown":
                file_layer = "core"
            if not file_version:
                continue
            
            if module_id not in modules:
                normalized_ver = _sv_normalize(file_version)
                modules[module_id] = {
                    "module_id": module_id,
                    "module_name": module_id,
                    "version": normalized_ver,
                    "layer": file_layer,
                    "update_date": __import__("datetime").datetime.now().strftime("%Y-%m-%d"),
                    "update_reason": "自动注册：启动校验发现新模块",
                    "update_summary": "版本校验自动注册",
                    "update_details": [f"源文件版本: {normalized_ver}"],
                    "compatible_with": [normalized_ver],
                    "dependencies": [],
                    "features": [],
                    "capabilities": [],
                    "user_notice": "",
                    "breaking_changes": [],
                    "migration_guide": None,
                    "author": "筱溪开发团队",
                    "status": "stable",
                }
                fixed_count += 1
        
        # ---- 如果有修复，写入 JSON 文件并重建注册表 ----
        if fixed_count > 0:
            with open(_vdata_path, "w", encoding="utf-8") as f:
                json.dump(vdata, f, ensure_ascii=False, indent=2)
            
            # 重建版本注册表全局单例（使后续调用获取最新数据）
            with contextlib.suppress(ImportError, AttributeError):
                from core.version_registry import VersionRegistry
                # 重置全局单例，下次 get_version_registry() 会自动重建
                _reg_ref_module = __import__("core.version_registry", fromlist=["_global_registry"])
                _reg_ref_module._global_registry = VersionRegistry()  # 豁免②:import 可选探测——依赖缺失=功能降级（正常路径）============================================================================
    return None
# 🛡️ 治理引擎根装配汇点（T2 边界）—— bootstrap_governance
# =============================================================================
# 🌟 用户红线要求：新增引擎必须接入，且接入要找到「最根源的汇点」。
# bootstrap_governance() 是两个治理引擎在 core 包边界的唯一装配入口：
#   汇点① core/__init__ 模块级调用（本文件，先于版本一致性检查）
#   汇点② config.__getattr__           → config_governance_engine（三规则治理）
#   汇点③ null_objects.get_null_factory → module_integrity_governance_engine（规范工厂）
#   汇点④ ai_controller「终极兜底补丁」  → adopt_or_report 统一接管
#   汇点⑤ register_engines.py / engine_integration_manager（接入登记）
#   汇点⑥ version_registry（版本可追溯）
# 幂等：重复调用不重复登记，报告带 already_bootstrapped 标记。

import contextlib
import threading as _gov_threading

_GOVERNANCE_BOOTSTRAP_LOCK = _gov_threading.Lock()
_governance_bootstrapped = False


def _register_authoritative_version_seeds(module_ids: tuple[str, ...]) -> dict[str, bool]:
    """按 module_id 从 version_registry 权威种子注册（单一数据源，消除字面量重复）。"""
    from core.version_registry import (
        authoritative_engine_seeds,
        authoritative_governance_seeds,
        get_version_registry,
    )
    seeds = {seed.module_id: seed for seed in (
        *authoritative_governance_seeds(), *authoritative_engine_seeds())}
    registry = get_version_registry()
    return {module_id: bool(registry.register_module(seeds[module_id]))
            for module_id in module_ids}


def bootstrap_governance():
    """装配配置治理引擎与模块完整性治理引擎（唯一根入口，幂等）。

    返回报告键：
      engines / engine_registry / version_registry / learned_defaults / integrity_audit
      already_bootstrapped（重复调用时为 True）
    """
    global _governance_bootstrapped

    report = {}
    with _GOVERNANCE_BOOTSTRAP_LOCK:
        already = _governance_bootstrapped

        # ---- 引擎单例（引擎自身线程安全、幂等） ----
        from core.config_governance_engine import get_config_governance_engine
        from core.module_integrity_governance_engine import get_module_integrity_governance_engine
        cfg_engine = get_config_governance_engine()
        integ_engine = get_module_integrity_governance_engine()

        if not already:
            # ---- 汇点⑤：接入登记（engine_integration_manager） ----
            try:
                from core.engine_integration_manager import get_engine_integration_manager
                mgr = get_engine_integration_manager()
                mgr.register_engine(
                    "config_governance_engine",
                    "core.config.__getattr__ / core.bootstrap_governance",
                    "配置治理引擎：治理 config 未定义常量的静默魔数回退（R1-调用方意图学习/R2-语义类别/R3-并行观察）",
                )
                mgr.mark_integrated("config_governance_engine")
                mgr.register_engine(
                    "module_integrity_governance_engine",
                    "core.null_objects.get_null_factory / core.ai_controller / core.bootstrap_governance",
                    "模块完整性治理引擎：治理组件退化为 Dummy/Stub（G1-工厂登记完整性/G2-规范单例/G3-现场替换/G4-覆盖汇点治理）",
                )
                mgr.mark_integrated("module_integrity_governance_engine")
                mgr.register_engine(
                    "regression_asset_contract_engine",
                    "tools.run_regression_gate 第一道闸 / core.core_fortress.CRITICAL_CORE_FILES / core.bootstrap_governance",
                    "回归资产契约引擎：治理测试资产被删/空壳化/脱锚（R1-总闸锚定/R2-覆盖完备/R3-反空壳/R4-conftest防误删/R5-指纹基线）",
                )
                mgr.mark_integrated("regression_asset_contract_engine")
                mgr.register_engine(
                    "xiaoxi_engine",
                    "core.config.call_ollama_safe / core.xiaoxi_engine.pipeline.facade / core.bootstrap_governance",
                    "筱溪自有LLM引擎：商业化售卖核心资产，双 Provider 传输（Ollama/HTTP OpenAI 兼容）+ 五工序管道收口 + 通用重试退避 + 极端自适应 9 行矩阵 + 密钥脱敏",
                )
                mgr.mark_integrated("xiaoxi_engine")
            except Exception as exc:
                print(f"[Governance] ⚠️ 引擎接入登记未完成: {exc}")

            # ---- 汇点⑥：版本可追溯（version_registry） ----
            try:
                # 🌟 单一数据源（反 R0801 字面量重复）：权威条目只在 version_registry 种子里定义，
                # 装配汇点按 module_id 取种子注册，字段文本不再在两处手工同步。
                _reg_results = _register_authoritative_version_seeds((
                    "config_governance_engine",
                    "module_integrity_governance_engine",
                    "regression_asset_contract_engine",
                    "xiaoxi_engine",
                ))
            except Exception as exc:
                print(f"[Governance] ⚠️ 版本登记未完成: {exc}")
                _reg_results = {}

            _governance_bootstrapped = True

        # 🌟【根源汇点·一劳永逸·幂等自愈】每次调用都确保治理引擎版本登记在场
        # （反打地鼠：历史事故=登记纯内存+一次性标志，注册表被 JSON 重载冲掉后
        # 不自愈 → 版本报告间歇性缺「配置治理引擎」。权威条目单一数据源见
        # core.version_registry.authoritative_governance_seeds()，注册表任何
        # 重建路径也会重放，此处再兜一道=装配汇点与数据汇点双保险。）
        try:
            from core.version_registry import get_version_registry as _gvr
            _gvr()._ensure_authoritative_entries()
        except Exception as _ensure_exc:
            # 降级路径禁 ✅ 假成功呈现——登记失败必须留痕（degradation_contract 契约）
            from core.degradation_contract import degraded_log
            print(degraded_log("core.bootstrap.version_registry", "ensure_failed",
                               f"治理引擎版本登记自愈失败: {_ensure_exc}"))

        # ---- 汇报（每次调用都产出新鲜报告，键恒定） ----
        try:
            from core.engine_integration_manager import get_engine_integration_manager
            _registry_view = get_engine_integration_manager().check_integrations()
        except Exception:
            _registry_view = {}
        if not already:
            report["version_registry"] = _reg_results
        else:
            report["version_registry"] = {"already_bootstrapped": True}

        report["engines"] = {
            "config_governance_engine": cfg_engine,
            "module_integrity_governance_engine": integ_engine,
        }
        report["engine_registry"] = _registry_view
        try:
            report["learned_defaults"] = cfg_engine.get_learned_defaults()
        except Exception:
            report["learned_defaults"] = {}
        try:
            report["integrity_audit"] = integ_engine.audit()
        except Exception:
            report["integrity_audit"] = {}
        report["already_bootstrapped"] = already

    return report


def _version_check_on_startup():
    """启动时自动执行版本校验与自修复（V3: 自动修复模式）。

    此函数在 core 包被导入时自动运行，检查版本一致性。
    V3 增强功能：发现版本不一致时自动修复 version_data.json（以源文件为准），
    修复成功后不再输出警告。

    V3 增强：
    - 发现版本不一致时自动修复 version_data.json（以源文件为准）
    - 修复 missing_from_registry（自动注册新模块）
    - 修复后重建版本注册表全局单例
    - 修复成功后不再输出警告（静默成功）
    - 仅在自动修复失败时才输出警告信息
    - 异常时优雅降级，不影响启动流程
    """
    try:
        sync = get_version_synchronizer()
        # 宽松模式：不对特殊/标记性模块严格要求版本一致
        result = sync.verify_consistency(include_special=False)

        if not result["consistent"]:
            issues = (
                result.get("mismatches", [])
                + result.get("missing_from_registry", [])
                + result.get("missing_from_files", [])
                + result.get("version_format_issues", [])
            )

            # [V3 增强] 尝试自动修复版本不一致问题
            fixed = _auto_fix_version_issues(sync, result)

            if fixed > 0:
                # 自动修复成功：通知用户已修复，然后直接返回（不报警）
                import warnings
                warnings.warn(
                    f"[版本自修复] 已自动修复 {fixed} 个版本不一致问题并重新加载注册表。",
                    RuntimeWarning,
                    stacklevel=2,
                )
                return  # 修复成功，不再输出版本不一致警告

            # 自动修复未生效（可能是 missing_from_files 或 version_format_issues）
            # 区分关键问题（核心模块版本不匹配）与次要问题
            critical_issues = [i for i in issues if isinstance(i, dict) and i.get("severity") == "critical"]
            minor_count = len(issues) - len(critical_issues)

            if critical_issues or minor_count >= 3:
                import warnings
                warnings.warn(
                    f"[版本警告] 发现 {len(issues)} 个版本不一致问题"
                    f"（关键: {len(critical_issues)}, 次要: {minor_count}）。"
                    f"请运行 show_consistency_report() 查看详情，"
                    f"或运行 show_maintenance_guide() 获取修复指南。",
                    RuntimeWarning,
                    stacklevel=2,
                )
            # 少于 3 个次要问题时不弹警告，避免干扰正常启动
    except Exception as e:
        # 治理移交：版本检查异常不再静默，交由治理引擎汇点接管留痕（历史降级泄漏措辞已根治）
        import warnings
        warnings.warn(
            f"[治理] 版本一致性检查异常，已交由治理引擎汇点（bootstrap_governance）接管留痕: {e}",
            RuntimeWarning,
            stacklevel=2,
        )


# 治理引擎装配（T2 边界汇点，必须先于版本一致性检查）
bootstrap_governance()

# 执行启动时版本校验（非阻塞，宽松模式）
_version_check_on_startup()


# =============================================================================
# 🏰 CoreFortress 核心文件堡垒防护系统
# =============================================================================
# 在所有核心模块加载完成后启动防护系统
# 功能：完整性校验 + 版本降级检测 + 自动备份 + 写保护 + 自我修复
# =============================================================================

def _core_fortress_protection_check():
    """启动 CoreFortress 核心文件堡垒防护。
    
    在版本校验之后运行，确保：
    1. 建立完整性基线
    2. 检测版本降级/文件覆盖
    3. 危险时自动修复
    4. 创建启动快照
    5. 锁定核心文件（只读）
    """
    try:
        # 静默模式：不阻塞启动，仅记录日志
        import threading

        from core.core_fortress import startup_protection_check
        # 延迟启动，避免影响启动速度
        def _delayed_check():
            import time
            time.sleep(2)  # 等待2秒，让主程序先启动
            try:
                startup_protection_check()
            except Exception as e:
                from core.fallback_trace import note_quiet_fallback
                note_quiet_fallback("__init__.993", e, hint="启动防护检查失败，主程序继续运行（防护静默降级，不影响启动）")
                # 防护系统失败不应影响主程序
        
        t = threading.Thread(target=_delayed_check, daemon=True, name="CoreFortress")
        t.start()
    except Exception as e:
        # 防护系统初始化失败不应阻塞启动
        import warnings
        warnings.warn(
            f"[CoreFortress] 防护系统初始化失败（已跳过）：{e}",
            RuntimeWarning,
            stacklevel=2,
        )


# 异步启动核心堡垒防护（不阻塞启动）
_core_fortress_protection_check()
