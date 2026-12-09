"""编程知识插件的参数边界与结构化错误契约。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "legacy_programming_plugin_contract", ROOT / "plugins" / "programming_knowledge_plugin.py"
)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


def test_invalid_search_params_do_not_reach_network():
    class Hub:
        def search(self, *args, **kwargs):
            raise AssertionError("非法参数不得进入网络搜索")

    plugin = module.ProgrammingKnowledgePlugin(hub=Hub())
    for value in ("abc", "0", "21", "-1"):
        result = plugin.execute(
            "programming_knowledge.search", {"query": "python", "max_results": value}
        )
        assert result["success"] is False
        assert result["action"] == "programming_knowledge.search"
        assert "max_results" in result["error"]


def test_valid_search_preserves_hub_contract():
    calls = []

    class Hub:
        def search(self, query, sources=None, max_results=5):
            calls.append((query, sources, max_results))
            return [{"title": "ok"}]

    plugin = module.ProgrammingKnowledgePlugin(hub=Hub())
    result = plugin.execute(
        "programming_knowledge.search",
        {"q": " python ", "sources": ["github"], "max_results": "3"},
    )
    assert result["success"] is True
    assert result["items"] == [{"title": "ok"}]
    assert calls == [("python", ["github"], 3)]


@pytest.mark.parametrize("sources", [["github", 1], ["", None], [b"github"]])
def test_search_rejects_non_string_sources(sources):
    class Hub:
        def search(self, *args, **kwargs):
            raise AssertionError("非法 sources 不得进入搜索")

    plugin = module.ProgrammingKnowledgePlugin(hub=Hub())
    result = plugin.execute(
        "programming_knowledge.search", {"query": "python", "sources": sources}
    )
    assert result["success"] is False
    assert "sources" in result["error"]


@pytest.mark.parametrize("action,params,field", [
    ("programming_knowledge.search", {"max_results": 5}, "query"),
    ("programming_knowledge.learn_url", {}, "url"),
    ("programming_knowledge.learn_github_repo", {"owner": "o"}, "repo"),
])
def test_required_fields_are_structured_errors(action, params, field):
    plugin = module.ProgrammingKnowledgePlugin(hub=object())
    result = plugin.execute(action, params)
    assert result["success"] is False
    assert field in result["error"]
