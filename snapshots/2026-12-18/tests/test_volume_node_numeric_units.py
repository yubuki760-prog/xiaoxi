"""卷纲数值字段必须经公开入口归一，旧 JSON 单位不能退回默认值。"""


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
