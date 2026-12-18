"""Memory graph loading must discard malformed nodes/edges independently."""

from __future__ import annotations

import json

from core.memory_graph import MemoryGraph


def _write_graph(tmp_path, payload):
    graph = MemoryGraph.__new__(MemoryGraph)
    graph.graph_dir = str(tmp_path)
    graph.graph_file = str(tmp_path / "knowledge_graph.json")
    with open(graph.graph_file, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    graph.nodes = {}
    graph.edges = []
    return graph


def test_non_mapping_root_uses_empty_graph(tmp_path):
    graph = _write_graph(tmp_path, [])

    graph._load()

    assert graph.nodes == {}
    assert graph.edges == []


def test_malformed_nodes_and_edges_are_filtered(tmp_path):
    graph = _write_graph(tmp_path, {
        "nodes": {
            "甲": {"type": "person", "attributes": {"状态": "受伤"}},
            "乙": {"type": "person", "attributes": {}},
            "坏节点": None,
            "坏属性": {"type": "person", "attributes": []},
        },
        "edges": [
            {"source": "甲", "target": "乙", "relation": "同盟", "attributes": {}},
            None,
            {"source": "甲"},
            {"source": [], "target": "甲", "relation": "坏端点"},
            {"source": "未知", "target": "甲", "relation": "师徒"},
            {"source": "甲", "target": "乙", "relation": "重复"},
        ],
    })

    graph._load()

    assert set(graph.nodes) == {"甲", "乙", "坏属性"}
    assert graph.nodes["坏属性"]["attributes"] == {}
    assert len(graph.edges) == 2
    text = graph.get_context_subgraph(["甲"], max_hops=1, max_nodes=5)
    assert "甲" in text
    assert "同盟" in text


def test_non_dict_node_container_uses_empty_nodes(tmp_path):
    graph = _write_graph(tmp_path, {"nodes": [], "edges": {}})

    graph._load()

    assert graph.nodes == {}
    assert graph.edges == []
