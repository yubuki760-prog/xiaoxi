"""架构依赖图回归：完整模块边、相对导入、反向影响面与动态候选。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH_DIR = ROOT / "tools" / "arch_health"
if str(ARCH_DIR) not in sys.path:
    sys.path.insert(0, str(ARCH_DIR))


def _load_tool_module(filename: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, ARCH_DIR / filename)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_dep_graph = _load_tool_module("_dep_graph.py", "arch_health_dep_graph")
impact_analysis = _load_tool_module("impact_analysis.py", "arch_health_impact_analysis")


def _write(path: Path, source: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _fixture_project(tmp_path: Path) -> Path:
    _write(tmp_path / "core" / "__init__.py")
    _write(tmp_path / "core" / "config.py", "VALUE = 1\n")
    _write(tmp_path / "core" / "paths.py")
    _write(tmp_path / "core" / "chapter_generator.py")
    _write(
        tmp_path / "core" / "ai_controller.py",
        "from .config import VALUE\n"
        "from core import paths\n"
        "import core.chapter_generator as chapter_generator\n"
        "import importlib\n"
        "importlib.import_module('core.runtime_plugin')\n"
        "def __getattr__(name):\n"
        "    raise AttributeError(name)\n",
    )
    _write(tmp_path / "core" / "gui.py", "from .ai_controller import AIController\n")
    _write(
        tmp_path / "core" / "xiaoxi_engine" / "__init__.py",
        "from . import registry\n",
    )
    _write(tmp_path / "core" / "xiaoxi_engine" / "registry.py")
    _write(tmp_path / "core" / "xiaoxi_engine" / "pipeline" / "__init__.py")
    _write(
        tmp_path / "core" / "xiaoxi_engine" / "pipeline" / "facade.py",
        "from ..registry import REGISTRY\n",
    )
    _write(tmp_path / "main.py", "from core.ai_controller import AIController\n")
    return tmp_path


def _build_fixture_graph(monkeypatch, tmp_path: Path):
    root = _fixture_project(tmp_path)
    monkeypatch.setattr(_dep_graph, "ROOT", root)
    monkeypatch.setattr(_dep_graph, "TARGETS", ["core", "main.py"])
    return _dep_graph.build_graph()


def _targets(graph, module: str) -> set[str]:
    return {target for target, _kind in graph["modules"][module]["imports"]}


def test_same_package_and_relative_imports_are_preserved(monkeypatch, tmp_path):
    graph = _build_fixture_graph(monkeypatch, tmp_path)

    ai_imports = _targets(graph, "core.ai_controller")
    assert "core.config" in ai_imports
    assert "core.paths" in ai_imports
    assert "core.chapter_generator" in ai_imports
    assert "core.ai_controller" not in ai_imports

    facade_imports = _targets(graph, "core.xiaoxi_engine.pipeline.facade")
    assert "core.xiaoxi_engine.registry" in facade_imports
    assert "core.xiaoxi_engine.registry" in _targets(graph, "core.xiaoxi_engine")


def test_impact_analysis_uses_module_level_reverse_edges(monkeypatch, tmp_path):
    graph = _build_fixture_graph(monkeypatch, tmp_path)
    result = impact_analysis.analyze(graph, "core.ai_controller", 2, False)

    assert "error" not in result, result
    affected = {name for depth in result["by_depth"].values() for name in depth}
    assert "core.gui" in affected
    assert "main" in affected
    assert result["direct_dependencies"] >= 3
    assert "tests_for_changes.py" in result["test_selector"]


def test_dynamic_imports_are_candidates_not_fake_static_edges(monkeypatch, tmp_path):
    graph = _build_fixture_graph(monkeypatch, tmp_path)
    ai = graph["modules"]["core.ai_controller"]

    assert ai["dynamic"]["module_getattr"] is True
    assert "core.runtime_plugin" in ai["dynamic"]["import_calls"]
    assert "core.runtime_plugin" not in _targets(graph, "core.ai_controller")


def test_graph_has_schema_version_and_module_fan_counts(monkeypatch, tmp_path):
    graph = _build_fixture_graph(monkeypatch, tmp_path)

    assert graph["graph_version"] >= 2
    ai = graph["modules"]["core.ai_controller"]
    assert ai["fan_in_count"] >= 2
    assert ai["fan_out_count"] >= 3
    assert graph["reverse"]["core.ai_controller"] == ["core.gui", "main"] or set(
        graph["reverse"]["core.ai_controller"]
    ) == {"core.gui", "main"}
    assert graph["packages"]["core"]["internal_import_edges"] >= 4
