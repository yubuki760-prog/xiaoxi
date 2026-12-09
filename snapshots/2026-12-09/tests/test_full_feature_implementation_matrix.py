# -*- coding: utf-8 -*-
"""M6 · 全功能实现矩阵测试（总闸合同：全功能实现矩阵）。

台账「微批次待办」行40 合同逐项对齐：
  I 全功能矩阵：
    1. FeatureCompletionCenter(project_root).FEATURES 7 键
       + build_feature_readiness_manifest(score>=0.66 -> ready)
    2. WritingInterfaceIntegrityChecker.REAL_INTERFACES 5 条
       + run() 三态 + RISKY_MARKERS
    3. MaximumCompletionCenter.GAP_PATTERNS 三类正则
       + scan_gaps()（排除 .runtime/build/dist）
    4. ModuleAvailabilityDetector（可选模块集中探测）
    5. LegacyCompatibilityRegistry(registry_file) + STATUS_BY_CATEGORY

总闸锚定（tools/run_regression_gate.py）：
    name = "全功能实现矩阵"
    command = "pytest tests/test_full_feature_implementation_matrix.py"

设计红线（conftest.py 三大护栏）：
    - 兜底监工：禁止 skip/xfail（触发即 FallbackTriggeredError）；
      本文件全部测试必须真实断言、真实通过。
    - 网络监工：defusedsocket 全程禁网，本文件零网络依赖。
    - 存储隔离：三大全局常量已重定向 tmp；本文件所有落盘一律走
      测试自带 tmp_path（构造函数传 tmp 根），对真实项目仅做只读验证。

⚠️ 写入安全约定：
    FeatureCompletionCenter / MaximumCompletionCenter / WritingInterfaceIntegrityChecker
    的 __init__ 或 run() 都会在 project_root 下建目录/落盘，因此凡涉及
    run() 的测试一律传 tmp_path 构造；对真实项目的实况验证只做只读静态检查。
"""

import json
import re
from pathlib import Path

from core.feature_completion_center import FeatureCompletionCenter
from core.legacy_compatibility_registry import (
    LegacyCompatibilityEntry,
    LegacyCompatibilityRegistry,
)
from core.maximum_completion_center import MaximumCompletionCenter
from core.module_availability_detector import (
    ModuleAvailabilityDetector,
    ModuleImportance,
    OptionalModule,
)
from core.writing_interface_integrity_checker import (
    WritingInterfaceIntegrityChecker,
)

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 件1：FeatureCompletionCenter（功能丰富度补全中心）
# ---------------------------------------------------------------------------


def test_01_features_dictionary_has_seven_keys_with_labels_and_artifacts():
    """件1-结构：FEATURES 恰为 7 键，每键含 label/artifacts；用户数据 6 条、快照 10 条。"""
    expected_keys = {
        "writing_interface_check",
        "web_research",
        "background_agent",
        "personality_training",
        "system_health",
        "maximum_completion",
        "legacy_compatibility",
    }
    assert set(FeatureCompletionCenter.FEATURES) == expected_keys

    for key, spec in FeatureCompletionCenter.FEATURES.items():
        assert isinstance(spec["label"], str) and spec["label"], f"{key} 缺少 label"
        assert isinstance(spec["artifacts"], list) and spec["artifacts"], f"{key} artifacts 为空"
        for rel in spec["artifacts"]:
            assert isinstance(rel, str) and rel, f"{key} 含非法 artifact 路径"

    # 用户数据 6 条；快照 = 用户数据 6 条 + 系统报告 4 条 = 10 条
    assert len(FeatureCompletionCenter.USER_DATA_FILES) == 6
    assert len(FeatureCompletionCenter.SNAPSHOT_FILES) == 10
    assert FeatureCompletionCenter.SNAPSHOT_FILES[:6] == FeatureCompletionCenter.USER_DATA_FILES


def test_02_readiness_manifest_scores_and_ready_threshold(tmp_path):
    """件1-就绪度：空项目 score=0/ready=False，补齐 artifacts 后 score=1/ready=True（阈值 0.66）。"""
    center = FeatureCompletionCenter(tmp_path)

    # 第一轮：tmp 空项目，所有 artifacts 均缺失
    manifest = center.build_feature_readiness_manifest()
    assert len(manifest["features"]) == 7
    assert manifest["average_score"] == 0.0
    for item in manifest["features"]:
        assert item["ready"] is False
        assert item["score"] == 0.0
        assert len(item["artifacts"]) == len(
            FeatureCompletionCenter.FEATURES[item["key"]]["artifacts"]
        )
        for art in item["artifacts"]:
            assert art["present"] is False

    # 落盘校验
    manifest_file = tmp_path / "data" / "feature_completion" / "feature_readiness_manifest.json"
    assert manifest_file.exists()
    assert json.loads(manifest_file.read_text(encoding="utf-8"))["features"]

    # 第二轮：补齐全量 web_research artifacts（仅 1 条）-> score=1.0 -> ready
    target = tmp_path / "core" / "web_research_report.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# web research report\n", encoding="utf-8")

    manifest2 = center.build_feature_readiness_manifest()
    by_key = {item["key"]: item for item in manifest2["features"]}
    assert by_key["web_research"]["score"] == 1.0
    assert by_key["web_research"]["ready"] is True
    assert by_key["web_research"]["artifacts"][0]["present"] is True
    # 其余功能仍为 0 分未就绪，证明阈值判定按功能独立计算
    assert by_key["writing_interface_check"]["ready"] is False


def test_03_run_produces_full_report_with_nondestructive_cleanup(tmp_path):
    """件1-闭环：run(auto_fix=False) 产出完整报告，清理预案必须是非破坏性。"""
    center = FeatureCompletionCenter(tmp_path)
    report = center.run(auto_fix=False)

    assert report["success"] is True
    assert set(report) == {
        "success",
        "created_at",
        "summary",
        "readiness",
        "privacy_inventory",
        "user_data_export",
        "snapshot",
        "cleanup_plan",
    }
    assert report["summary"]["feature_count"] == 7
    assert report["summary"]["snapshot_created"] is False  # auto_fix=False 不建快照

    # 隐私红线：默认清理预案必须 destructive=False，只预览不删除
    assert report["cleanup_plan"]["destructive"] is False
    assert report["cleanup_plan"]["targets"] == []

    # 落盘 json + md 双产物
    out_dir = tmp_path / "data" / "feature_completion"
    assert (out_dir / "feature_completion_report.json").exists()
    md = (out_dir / "feature_completion_report.md").read_text(encoding="utf-8")
    assert "功能就绪度" in md and "隐私边界" in md


# ---------------------------------------------------------------------------
# 件2：WritingInterfaceIntegrityChecker（写作接口完整性检查器）
# ---------------------------------------------------------------------------


def test_04_real_interfaces_and_risky_markers_static_truth():
    """件2-实况：REAL_INTERFACES 5 条映射 + RISKY_MARKERS 5 标记；真实项目 5 接口类定义逐一命中。"""
    checker_cls = WritingInterfaceIntegrityChecker
    expected = {
        "outline_manager": ("core/outline_manager.py", "OutlineManager"),
        "chapter_generator": ("core/chapter_generator.py", "ChapterGenerator"),
        "quality_inspector": ("core/quality_inspector.py", "QualityInspector"),
        "context_builder": ("core/context_builder.py", "ContextBuilder"),
        "revision_manager": ("core/novel_revision_manager.py", "NovelRevisionManager"),
    }
    assert checker_cls.REAL_INTERFACES == expected
    assert checker_cls.RISKY_MARKERS == ("Stub", "Dummy", "占位", "去大纲模式", "默认大纲")

    # 对真实项目做只读静态复算：每个接口文件必须存在且类定义可被正则命中
    for key, (rel, class_name) in expected.items():
        path = ROOT / rel
        assert path.exists(), f"{key} 接口文件缺失：{rel}"
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert re.search(rf"\bclass\s+{re.escape(class_name)}\b", text), (
            f"{key} 未找到 class {class_name} 定义（{rel}）"
        )


def test_05_check_real_interface_three_states(tmp_path):
    """件2-三态：missing / real / stub_or_dummy / incomplete 四分支精确分流。"""
    checker = WritingInterfaceIntegrityChecker(tmp_path)

    # ① 文件不存在 -> missing
    state = checker._check_real_interface("ghost.py", "Ghost")
    assert state["status"] == "missing"

    # ② 类定义存在 -> real（带体积与风险标记列表）
    real_file = tmp_path / "real_mod.py"
    real_file.write_text("class Foo:\n    pass\n", encoding="utf-8")
    state = checker._check_real_interface("real_mod.py", "Foo")
    assert state["status"] == "real"
    assert state["size"] == real_file.stat().st_size
    assert state["risky_markers"] == []

    # ③ 无目标类但含 Stub 标记 -> stub_or_dummy
    stub_file = tmp_path / "stub_mod.py"
    stub_file.write_text("# Stub 保险实现\nclass Other:\n    pass\n", encoding="utf-8")
    state = checker._check_real_interface("stub_mod.py", "Foo")
    assert state["status"] == "stub_or_dummy"
    assert state["risky_markers"] == ["Stub"]

    # ④ 无目标类也无风险标记 -> incomplete
    plain_file = tmp_path / "plain_mod.py"
    plain_file.write_text("class Other:\n    pass\n", encoding="utf-8")
    state = checker._check_real_interface("plain_mod.py", "Foo")
    assert state["status"] == "incomplete"
    assert state["risky_markers"] == []


def test_05b_run_requires_real_assembly_not_just_class_definition(tmp_path):
    """类存在但控制器未组装/注入时，不得把接口当作已接线。"""
    core = tmp_path / "core"
    core.mkdir()
    for rel, class_name in WritingInterfaceIntegrityChecker.REAL_INTERFACES.values():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"class {class_name}:\n    pass\n", encoding="utf-8")
    (core / "ai_controller.py").write_text("class AIController:\n    pass\n", encoding="utf-8")
    (core / "ai_controller_component_init_mixin.py").write_text("class Init:\n    pass\n", encoding="utf-8")

    checker = WritingInterfaceIntegrityChecker(tmp_path)
    report = checker.run()

    assert report["success"] is False
    assert set(report["summary"]["broken_interfaces"]) == set(checker.REAL_INTERFACES)
    assert all(report["checks"][key]["wired"] is False for key in checker.REAL_INTERFACES)
    assert any("未发现真实组装" in report["checks"][key]["wiring_message"] for key in checker.REAL_INTERFACES)


def test_05b_commented_assembly_does_not_count_as_wiring(tmp_path):
    controller = tmp_path / "core" / "ai_controller.py"
    controller.parent.mkdir(parents=True)
    controller.write_text(
        "# self.chapter_generator = ChapterGenerator(\n"
        "#     outline_manager=self.outline_manager, context_builder=self.context_builder)\n",
        encoding="utf-8",
    )
    checker = WritingInterfaceIntegrityChecker(tmp_path)
    state = checker._check_runtime_wiring("chapter_generator")
    assert state["wired"] is False
    assert state["evidence"] == []


def test_05b_created_inspector_without_chapter_injection_is_not_wired(tmp_path):
    init_file = tmp_path / "core" / "ai_controller_component_init_mixin.py"
    init_file.parent.mkdir(parents=True)
    init_file.write_text(
        "class Init:\n"
        "    def setup(self):\n"
        "        self.quality_inspector = QualityInspector(self.log, self)\n",
        encoding="utf-8",
    )
    checker = WritingInterfaceIntegrityChecker(tmp_path)
    assert checker._check_runtime_wiring("quality_inspector")["wired"] is False


def test_05c_real_project_runtime_wiring_evidence_is_present():
    """真实控制器中的关键赋值与依赖注入必须能被检查器定位。"""
    checker = WritingInterfaceIntegrityChecker(ROOT)
    for key in checker.REAL_INTERFACES:
        state = checker._check_runtime_wiring(key)
        assert state["wired"] is True, (key, state)
        assert state["evidence"]


def test_06_run_on_empty_project_reports_high_risk_and_writes_report(tmp_path):
    """件2-run：空项目下 5 接口全缺 -> 8 检查项、risk=high、success=False、报告落盘。"""
    checker = WritingInterfaceIntegrityChecker(tmp_path)
    report = checker.run()

    # 8 个检查项 = 5 接口 + 大纲开关 + 写作规则 + stub 文件
    expected_checks = {
        "outline_manager",
        "chapter_generator",
        "quality_inspector",
        "context_builder",
        "revision_manager",
        "outline_generation_switch",
        "workflow_rules",
        "stub_files",
    }
    assert set(report["checks"]) == expected_checks

    summary = report["summary"]
    assert summary["real_interface_count"] == 0
    assert summary["expected_interface_count"] == 5
    assert set(summary["broken_interfaces"]) == {
        "outline_manager",
        "chapter_generator",
        "quality_inspector",
        "context_builder",
        "revision_manager",
    }
    # risk_score = 5缺*2 + 大纲unknown(0) + 规则missing(1) = 11 -> high
    assert report["risk_level"] == "high"
    assert report["success"] is False
    assert "风险等级：high" in report["user_view"]
    assert "疑似异常接口" in report["user_view"]

    # 报告落盘（project_root 由构造参数注入，此处为 tmp）
    written = (
        tmp_path / "data" / "self_engine_center" / "records"
        / "writing_interface_integrity_report.json"
    )
    assert written.exists()
    assert json.loads(written.read_text(encoding="utf-8"))["risk_level"] == "high"


def test_07_outline_switch_workflow_rules_and_stub_files_branches(tmp_path):
    """件2-分支：大纲开关三态、写作规则五态、stub 文件检测逐支验证。"""
    checker = WritingInterfaceIntegrityChecker(tmp_path)

    # --- 大纲开关：无配置 -> unknown；True -> enabled；False -> disabled ---
    assert checker._check_outline_switch()["status"] == "unknown"

    config_dir = tmp_path / "core"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "config.py"
    config_file.write_text("ENABLE_OUTLINE_GENERATION = True\n", encoding="utf-8")
    state = checker._check_outline_switch()
    assert state["status"] == "enabled" and state["value"] is True

    config_file.write_text("ENABLE_OUTLINE_GENERATION = False\n", encoding="utf-8")
    state = checker._check_outline_switch()
    assert state["status"] == "disabled" and state["value"] is False

    # --- 写作规则：缺失 -> missing；坏 JSON -> broken；无启用 -> inactive；有启用 -> active ---
    assert checker._check_workflow_rules()["status"] == "missing"

    rules_dir = tmp_path / "data" / "self_awareness"
    rules_dir.mkdir(parents=True, exist_ok=True)
    rules_file = rules_dir / "workflow_rules.json"
    rules_file.write_text("{broken json", encoding="utf-8")
    assert checker._check_workflow_rules()["status"] == "broken"

    rules_file.write_text(json.dumps({"writing_steps": []}), encoding="utf-8")
    assert checker._check_workflow_rules()["status"] == "inactive"

    rules_file.write_text(
        json.dumps(
            {
                "writing_steps": [
                    {"id": "s1", "enabled": True, "phase": "pre_chapter_prompt"},
                    {"id": "s2", "enabled": False, "phase": "mid_chapter_prompt"},
                    {"id": "s3", "enabled": True, "phase": "post_chapter_review"},
                    {"id": "s4", "enabled": True, "phase": "unrelated_phase"},
                ]
            }
        ),
        encoding="utf-8",
    )
    state = checker._check_workflow_rules()
    assert state["status"] == "active"
    assert state["step_count"] == 2  # s2 未启用、s4 阶段不在三集合，均被排除
    assert state["ids"] == ["s1", "s3"]

    # --- stub 文件：不存在 -> clean；存在且含风险标记 -> present ---
    assert checker._check_stub_files()["status"] == "clean"

    stub_dir = tmp_path / "core"
    (stub_dir / "outline_stub.py").write_text("# 占位保险\n", encoding="utf-8")
    state = checker._check_stub_files()
    assert state["status"] == "present"
    assert state["hits"][0]["path"] == "core/outline_stub.py"
    assert "占位" in state["hits"][0]["markers"]


# ---------------------------------------------------------------------------
# 件3：MaximumCompletionCenter（最大完整实现中心）
# ---------------------------------------------------------------------------


def test_08_gap_patterns_three_categories_match_samples():
    """件3-正则：GAP_PATTERNS 恰为 todo/placeholder/fallback 三类且各自命中样例。"""
    categories = [name for name, _ in MaximumCompletionCenter.GAP_PATTERNS]
    assert categories == ["todo", "placeholder", "fallback"]
    for _, pattern in MaximumCompletionCenter.GAP_PATTERNS:
        assert isinstance(pattern, type(re.compile("")))

    by_name = dict(MaximumCompletionCenter.GAP_PATTERNS)
    assert by_name["todo"].search("TODO: 后续补充该功能")
    assert by_name["todo"].search("待实现的接口")
    assert by_name["placeholder"].search("raise NotImplementedError")
    assert by_name["placeholder"].search("这里是占位内容")
    assert by_name["fallback"].search("服务不可用时走 fallback")
    assert by_name["fallback"].search("网络异常时兜底返回空")


def test_09_scan_gaps_excludes_runtime_build_dist_and_run_reports(tmp_path):
    """件3-扫描：scan_gaps 排除 .runtime/build/dist/__pycache__；run(auto_fix=False) 汇总报告。"""
    # 有效目标：项目正常代码
    (tmp_path / "core_ok.py").write_text("# TODO 补充核心功能\n", encoding="utf-8")
    # 排除目录：均埋入 TODO 诱饵，任何一条被扫到即测试失败
    for rel in (".runtime/lib.py", "build/gen.py", "dist/pkg.py", "__pycache__/c.py"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# TODO 不该被扫到\n", encoding="utf-8")

    center = MaximumCompletionCenter(tmp_path)
    gaps = center.scan_gaps()

    paths = {gap["path"] for gap in gaps}
    assert "core_ok.py" in paths, "正常代码中的 TODO 未被扫描"
    for banned in (".runtime/", "build/", "dist/", "__pycache__/"):
        offenders = [p for p in paths if p.startswith(banned)]
        assert not offenders, f"排除目录被误扫：{offenders}"

    # run(auto_fix=False)：不接补丁接口，只做扫描与报告
    report = center.run(auto_fix=False)
    assert report["success"] is True
    assert set(report["summary"]) == {
        "gap_count",
        "managed_gap_count",
        "implementable_now_count",
        "important_blocked_count",
        "theoretical_should_implement_count",
        "interface_reserve_count",
        "patch_created_count",
    }
    assert report["summary"]["gap_count"] == len(gaps)
    assert report["summary"]["patch_created_count"] == 0  # auto_fix=False 不生成补丁
    for gap in report["gaps"]:
        assert gap["strategy"] in {
            "implementable_now",
            "managed_important_blocked",
            "theoretical_should_implement",
        }
        assert gap["next_action"]

    # 接口余裕：7 条契约 + 兼容策略 4 键
    reserve = report["interface_reserve"]
    assert len(reserve["reserves"]) == 7
    assert set(reserve["compatibility_policy"]) == {
        "unknown_fields",
        "missing_fields",
        "duplicate_keys",
        "unavailable_external_dependency",
    }

    # 三件落盘产物
    out_dir = tmp_path / "data" / "maximum_completion"
    for name in (
        "maximum_completion_report.json",
        "maximum_completion_report.md",
        "managed_gap_registry.json",
        "interface_compatibility_reserve.json",
    ):
        assert (out_dir / name).exists(), f"缺少产物：{name}"


# ---------------------------------------------------------------------------
# 件4：ModuleAvailabilityDetector（模块可用性集中探测器）
# ---------------------------------------------------------------------------

_PRE_REGISTERED = {
    "thermal_guard",
    "dynamic_worldview_engine",
    "writing_quality_tracker",
    "emotional_arc_engine",
    "conflict_arc_tracker",
    "plot_phase_judge_engine",
    "setting_catalog_manager",
    "hierarchical_outline_engine",
    "volume_key_node_engine",
    "capability_association_hub",
    "cross_module_coordinator",
    "outline_enhancement_engine",
    "safe_utils",
    "defensive_base",
    "opening_chapter_engine",
}


def test_10_detector_registry_probe_and_singleton_paths():
    """件4-探测：重要度 4 枚举、15 个预注册模块、未注册返回空、注册后可用并可取实例。"""
    assert {item.value for item in ModuleImportance} == {
        "critical",
        "important",
        "medium",
        "low",
    }

    # 可选模块描述符
    desc = OptionalModule(
        module_path="core.demo_engine",
        factory_name="get_demo",
        importance=ModuleImportance.IMPORTANT,
        description="演示",
    )
    assert desc.name == "demo_engine"
    assert desc._available is None  # 未探测初始态

    # 导入即完成 15 个已知模块的元数据预注册（只登记、不导入目标）
    assert set(ModuleAvailabilityDetector._modules) == _PRE_REGISTERED

    # 未注册名：三种查询全部安全返回空
    assert ModuleAvailabilityDetector.is_available("m6_never_registered") is False
    assert ModuleAvailabilityDetector.get_module("m6_never_registered") is None
    assert ModuleAvailabilityDetector.get_instance("m6_never_registered") is None

    # 注册标准库 json 模块做真实探测（零副作用），完毕后清理，避免污染全局注册表
    ModuleAvailabilityDetector.register_module(
        OptionalModule(module_path="json", factory_name="")
    )
    try:
        assert ModuleAvailabilityDetector.is_available("json") is True
        import json as json_module

        assert ModuleAvailabilityDetector.get_module("json") is json_module
        assert ModuleAvailabilityDetector.get_instance("json") is json_module
    finally:
        ModuleAvailabilityDetector._modules.pop("json", None)

    assert "json" not in ModuleAvailabilityDetector._modules


# ---------------------------------------------------------------------------
# 件5：LegacyCompatibilityRegistry（旧版兼容状态注册表）
# ---------------------------------------------------------------------------


def test_11_classify_maps_category_to_status_strategy_and_target():
    """件5-分类：STATUS/STRATEGY/TARGET 三表 4 键对齐；四类映射与未知类回退精确。"""
    assert LegacyCompatibilityRegistry.STATUS_BY_CATEGORY == {
        "patch": "active_patch_adapter",
        "stub_or_dummy": "visible_fallback_adapter",
        "legacy_compat": "managed_legacy_compatibility",
        "duplicate_entry": "managed_forwarding_entry",
    }
    assert set(LegacyCompatibilityRegistry.STRATEGY_BY_CATEGORY) == {
        "patch",
        "stub_or_dummy",
        "legacy_compat",
        "duplicate_entry",
    }
    assert set(LegacyCompatibilityRegistry.TARGET_BY_CATEGORY) == {
        "patch",
        "stub_or_dummy",
        "legacy_compat",
        "duplicate_entry",
    }

    registry = LegacyCompatibilityRegistry()  # 纯内存（不落盘）

    for category, status in LegacyCompatibilityRegistry.STATUS_BY_CATEGORY.items():
        entry = registry.classify({"path": f"core/{category}.py", "category": category})
        assert isinstance(entry, LegacyCompatibilityEntry)
        assert entry.status == status
        assert entry.managed is True
        assert entry.strategy == LegacyCompatibilityRegistry.STRATEGY_BY_CATEGORY[category]
        assert entry.compatibility_target == LegacyCompatibilityRegistry.TARGET_BY_CATEGORY[category]
        assert entry.updated_at
        assert entry.tags == []

    # 未知类别回退到 legacy_compat 语义（status/target 默认，strategy 兜底文案）
    fallback = registry.classify({"path": "core/mystery.py", "category": "mystery"})
    assert fallback.status == "managed_legacy_compatibility"
    assert fallback.compatibility_target == "current_primary_module"
    assert fallback.strategy  # 兜底策略非空

    # 缺 category 时默认 legacy_compat
    assert registry.classify({"path": "core/none.py"}).category == "legacy_compat"

    # 条目字典化 roundtrip
    entry = registry.get_entry("core/patch.py")
    clone = LegacyCompatibilityEntry.from_dict(entry.to_dict())
    assert clone == entry

    # 过滤与统计（4 类循环 + mystery + 缺省 none，共 6 条，全部 core/ 前缀）
    assert len(registry.filter(category="patch")) == 1
    assert len(registry.filter(path_prefix="core/")) == 6
    stats = registry.get_statistics()
    assert stats["total"] == 6
    assert stats["managed"] == 6
    assert sum(stats["by_category"].values()) == 6
    assert stats["by_category"]["legacy_compat"] == 2  # 四类循环 1 + 缺省 none 1


def test_12_registry_file_persistence_roundtrip(tmp_path):
    """件5-持久化：registry_file 自动存盘 -> 新实例加载恢复；更新/删除/统计联动。"""
    reg_file = tmp_path / "legacy_registry.json"
    registry = LegacyCompatibilityRegistry(registry_file=reg_file)

    entries = registry.batch_classify(
        [
            {"path": "core/old_a.py", "category": "patch"},
            {"path": "core/old_b.py", "category": "legacy_compat"},
        ]
    )
    assert len(entries) == 2
    assert reg_file.exists(), "batch_classify 未触发持久化"
    saved = json.loads(reg_file.read_text(encoding="utf-8"))
    assert set(saved["entries"]) == {"core/old_a.py", "core/old_b.py"}
    assert saved["status_by_category"] == LegacyCompatibilityRegistry.STATUS_BY_CATEGORY

    # 新实例按 registry_file 自动加载
    revived = LegacyCompatibilityRegistry(registry_file=reg_file)
    assert len(revived.all_entries()) == 2
    assert revived.get_entry("core/old_a.py").status == "active_patch_adapter"
    assert revived.get_entry("core/old_b.py").status == "managed_legacy_compatibility"

    # 过滤 + 统计
    assert len(revived.filter(status="active_patch_adapter")) == 1
    assert revived.get_statistics()["total"] == 2

    # 更新：改备注并刷新时间戳
    before = revived.get_entry("core/old_a.py").updated_at
    updated = revived.update_entry("core/old_a.py", notes="已迁移至新版")
    assert updated.notes == "已迁移至新版"
    assert updated.updated_at >= before

    # 删除：存在 -> True 并落盘；不存在 -> False
    assert revived.remove_entry("core/old_b.py") is True
    assert revived.remove_entry("core/old_b.py") is False
    assert len(revived.all_entries()) == 1

    # 磁盘状态与内存一致
    disk = json.loads(reg_file.read_text(encoding="utf-8"))
    assert set(disk["entries"]) == {"core/old_a.py"}


def test_13_volume_node_numeric_units_survive_public_entrypoint():
    """卷纲旧 JSON 的“80章/7个”不能被当成无效值退回 10 章/5 节点。"""
    from core.volume_key_node_engine import VolumeKeyNodeEngine

    engine = VolumeKeyNodeEngine()

    def force_structured_fallback(**kwargs):
        raise RuntimeError("offline")

    engine._generate_nodes_with_llm = force_structured_fallback

    nodes = engine.generate_key_nodes(
        {"volume_name": "旧卷纲", "estimated_chapters": "80章"},
        node_count="7个",
    )

    assert len(nodes) == 7
    assert nodes[-1]["estimated_chapter"] == 72
    assert all(node["title"] and node["description"] for node in nodes)
    assert all(node["estimated_chapter"] >= 1 for node in nodes)
    assert [node["estimated_chapter"] for node in nodes] == sorted(
        node["estimated_chapter"] for node in nodes
    )

    first_volume = engine.generate_key_nodes(
        {"volume_name": "第一卷", "estimated_chapters": "80章"},
        is_first_volume=True,
    )
    assert len(first_volume) == 6
    assert first_volume[0]["node_type"] == "setup_exposition"
    assert first_volume[-1]["estimated_chapter"] == 76

    for invalid in (None, "unknown", 0, -3):
        fallback = engine.generate_key_nodes(
            {"volume_name": f"无效章数-{invalid}", "estimated_chapters": invalid}
        )
        assert fallback[-1]["estimated_chapter"] == 9
