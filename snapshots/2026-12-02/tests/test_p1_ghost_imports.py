"""P1 幽灵引擎引用清理回归用例（TDD 红灯先行）。

契约（P1 批 · 2026-10-17）：
- A. stock_model_version_manager：删除零调用 A/B 四方法 + _save_ab_experiments，
     全文不留 ab_testing_framework 字面量（docstring 去虚标）；
- B. ai_controller：adaptive_quality_engine 幻影导入改 None 占位（照 outline_preflight 先例）；
- C. knowledge_gap_researcher：_web_search 改显式禁用 stub（禁 try/except 遮蔽幻影导入），
     连带删除孤儿 helper _build_search_queries / _assess_credibility；
- D. event_bus.py 双路导入 = V1.39.11 有意设计，不改（留档裁决，不测）。
"""
from pathlib import Path
from types import SimpleNamespace

from core.knowledge_gap_researcher import KnowledgeGapResearcher
from core.stock_model_version_manager import StockModelVersionManager

_CORE = Path(__file__).resolve().parent.parent / "core"

_AB_METHODS = (
    "create_ab_test",
    "record_ab_prediction_result",
    "conclude_ab_test",
    "get_ab_experiment_status",
    "_save_ab_experiments",
)


def test_stock_model_version_manager_no_ab_framework_phantom():
    """契约 A：源码守卫——幻影模块字面量与已删方法名不得再现。"""
    src = (_CORE / "stock_model_version_manager.py").read_text(encoding="utf-8")
    assert "ab_testing_framework" not in src
    for name in _AB_METHODS:
        assert f"def {name}" not in src


def test_stock_model_version_manager_ab_methods_removed():
    """契约 A：类上 5 个零调用方法全部移除（deadcode.json 佐证 never used）。"""
    for name in _AB_METHODS:
        assert not hasattr(StockModelVersionManager, name)


def test_ai_controller_adaptive_quality_engine_none_placeholder():
    """契约 B：幻影导入移除，属性以 None 占位保留（休眠接线）。"""
    src = (_CORE / "ai_controller.py").read_text(encoding="utf-8")
    assert "from .adaptive_quality_engine import" not in src
    assert "adaptive_quality_engine" in src
    assert "self.adaptive_quality_engine = None" in src


def test_knowledge_gap_researcher_web_search_explicit_disabled():
    """契约 C：web_search 幻影导入移除，孤儿 helper 删除。"""
    src = (_CORE / "knowledge_gap_researcher.py").read_text(encoding="utf-8")
    assert "from .web_search import" not in src
    assert "def _build_search_queries" not in src
    assert "def _assess_credibility" not in src


def test_web_search_returns_empty_for_llm_fallback():
    """契约 C：显式禁用 stub 返回空列表，_research_gap 自然回落 _llm_reasoning。"""
    researcher = KnowledgeGapResearcher()
    results = researcher._web_search(SimpleNamespace(), 3)
    assert results == []
