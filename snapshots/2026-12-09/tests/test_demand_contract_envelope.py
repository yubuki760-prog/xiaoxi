"""Task 2 契约外壳：demand/ingress/evidence/unrecognized 可序列化且不丢原文。"""

from core.user_demand_parser import UserDemandParser


def test_parse_demand_records_ingress_and_numeric_evidence() -> None:
    parser = UserDemandParser()
    demand = parser.parse_demand(
        "共 10 章，总共 20000 字，写一个故事",
        ingress_message_id="msg-1",
        request_hash="hash-1",
    )
    data = demand.to_dict()

    assert data["demand_id"]
    assert data["ingress_message_id"] == "msg-1"
    assert data["request_hash"] == "hash-1"
    assert data["raw_prompt"] == "共 10 章，总共 20000 字，写一个故事"
    assert data["field_sources"]["total_chapters"]["source"] == "user_explicit"
    assert data["field_sources"]["words_per_chapter"]["source"] == "derived"
    assert data["parse_path"] == "deterministic_semantic_hybrid"
    assert isinstance(data["unrecognized"], list)
    assert isinstance(data["action_results"], list)


def test_demand_id_is_not_ingress_message_id() -> None:
    parser = UserDemandParser()
    first = parser.parse_demand("写一个故事", ingress_message_id="msg-1")
    second = parser.parse_demand("写一个故事", ingress_message_id="msg-1")

    assert first.ingress_message_id == second.ingress_message_id
    assert first.demand_id != second.demand_id
