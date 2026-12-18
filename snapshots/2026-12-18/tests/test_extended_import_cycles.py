"""扩展架构脱环回归；从 test_import_cycles 原样外移，保持断言与覆盖。"""
from __future__ import annotations

from tests.test_import_cycles import build_import_graph, in_same_cycle


def test_no_cycle_outline_support_application_service() -> None:
    """大纲生成辅助实现不得让 controller support 与应用服务互相回导入。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "ai_controller_outline_support", "outline_application_service"), (
        "ai_controller_outline_support ↔ outline_application_service 仍存在静态 import 循环："
        f"support→{sorted(graph.get('ai_controller_outline_support', ()))} "
        f"service→{sorted(graph.get('outline_application_service', ()))}"
    )


def test_no_cycle_stock_scan_news_learning() -> None:
    """全 A 扫描 mixin 不得为回退抓取器反向导入新闻学习门面。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "stock_all_a_scan_mixin", "stock_news_learning"), (
        "stock_all_a_scan_mixin ↔ stock_news_learning 仍存在静态 import 循环："
        f"scan→{sorted(graph.get('stock_all_a_scan_mixin', ()))} "
        f"news→{sorted(graph.get('stock_news_learning', ()))}"
    )


def test_no_cycle_stock_quality_scan_support_monitor() -> None:
    """扫描辅助层不得为数据类、常量或枚举反向导入监控门面。"""
    graph = build_import_graph()
    assert not in_same_cycle(
        graph, "stock_quality_scan_support", "stock_data_quality_monitor"
    ), (
        "stock_quality_scan_support ↔ stock_data_quality_monitor 仍存在静态 import 循环："
        f"support→{sorted(graph.get('stock_quality_scan_support', ()))} "
        f"monitor→{sorted(graph.get('stock_data_quality_monitor', ()))}"
    )


def test_no_cycle_user_demand_parser_analysis() -> None:
    """需求解析 mixin 不得为兼容包装反向导入组装 parser。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "user_demand_parser", "user_demand_analysis_mixin"), (
        "user_demand_parser ↔ user_demand_analysis_mixin 仍存在静态 import 循环："
        f"parser→{sorted(graph.get('user_demand_parser', ()))} "
        f"analysis→{sorted(graph.get('user_demand_analysis_mixin', ()))}"
    )


def test_no_cycle_projection_archive_context_status() -> None:
    """归档状态实现不得反向依赖继续导出它的上下文状态门面。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "projection_archive_status", "projection_context_status"), (
        "projection_archive_status ↔ projection_context_status 仍存在静态 import 循环"
    )


def test_no_cycle_self_upgrade_engine_initializer() -> None:
    """初始化器不得为通用工厂helper反向依赖自升级引擎。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "ai_self_upgrade_engine", "engine_initializer"), (
        "ai_self_upgrade_engine ↔ engine_initializer 仍存在静态 import 循环"
    )


def test_no_cycle_outline_manager_traditional_generator() -> None:
    """传统大纲生成器不得为缺章补充helper反向导入组装manager。"""
    graph = build_import_graph()
    assert not in_same_cycle(graph, "outline_manager", "outline_traditional_generator_mixin"), (
        "outline_manager ↔ outline_traditional_generator_mixin 仍存在静态 import 循环"
    )


def test_no_cycle_book_fact_detectors_share_leaf_contract() -> None:
    """日期/金额检测器不得为共享finding构造器反向依赖聚合模块。"""
    graph = build_import_graph()
    for detector in ("character_timeline_entries", "setting_consistency_auditor"):
        assert not in_same_cycle(graph, "book_narrative_candidates", detector), (
            f"book_narrative_candidates ↔ {detector} 仍存在静态 import 循环"
        )


def test_no_cycle_writing_plan_migration_project_service() -> None:
    """迁移器不得依赖整个项目服务，项目服务也不得反向依赖迁移门面。"""
    graph = build_import_graph()
    assert not in_same_cycle(
        graph, "writing_plan_migration", "writing_project_service"
    ), "writing_plan_migration ↔ writing_project_service 仍存在静态 import 循环"


def test_no_cycle_unified_outline_component() -> None:
    """统一大纲的 models/状态机/mixin 不得反向依赖组装流水线。"""
    modules = [
        "unified_outline_chapter_mixin",
        "unified_outline_compat_mixin",
        "unified_outline_crud_mixin",
        "unified_outline_generation_mixin",
        "unified_outline_governance_mixin",
        "unified_outline_models",
        "unified_outline_pipeline",
    ]
    graph = build_import_graph()
    cyclic_pairs = [
        (a, b)
        for index, a in enumerate(modules)
        for b in modules[index + 1 :]
        if in_same_cycle(graph, a, b)
    ]
    assert not cyclic_pairs, (
        "unified_outline 仍有模块处于同一循环分量："
        + "; ".join(f"{a} ↔ {b}" for a, b in cyclic_pairs)
    )
