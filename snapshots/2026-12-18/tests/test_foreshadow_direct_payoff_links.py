import json

from core.foreshadowing_models import ForeshadowingSeed, PayoffEvent, PayoffLink
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


def _manager(tmp_path):
    manager = ForeshadowingPayoffManager(state_file=tmp_path / "foreshadow.json")
    manager._config["enable_event_bus"] = False
    return manager


def _seed(manager, chapter=1):
    return manager.plant_seed(ForeshadowingSeed(
        description="古剑残片", chapter_planted=chapter, importance_score=0.9,
    ))


def test_record_payoff_with_linked_seed_creates_queryable_link(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)

    payoff_id = manager.record_payoff(PayoffEvent(
        description="古剑重铸", chapter_num=8, linked_seed_ids=[seed_id],
        emotional_impact=0.9,
    ))

    links = manager.get_links_for_seed(seed_id)
    assert len(links) == 1
    assert links[0].payoff_id == payoff_id
    assert links[0].seed_id == seed_id
    estimate = manager.get_payoff_satisfaction_estimate(seed_id)
    assert estimate["stage"] == "partial"
    assert estimate["factors"]["total_payoffs"] == 1
    assert estimate["satisfaction"] > 0


def test_direct_payoff_link_survives_restart_without_duplicate(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="真相揭晓", chapter_num=9, linked_seed_ids=[seed_id],
    ))
    manager.record_payoff(PayoffEvent(
        description="重复提交同一关联", chapter_num=9,
        payoff_id=payoff_id, linked_seed_ids=[seed_id],
    ))

    reloaded = ForeshadowingPayoffManager(state_file=manager._state_file)
    links = reloaded.get_links_for_payoff(payoff_id)
    assert len(links) == 1
    assert links[0].seed_id == seed_id


def test_update_payoff_linked_seed_ids_backfills_only_new_links(tmp_path):
    manager = _manager(tmp_path)
    first = _seed(manager)
    second = _seed(manager, chapter=2)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="双伏笔回收", chapter_num=10, linked_seed_ids=[first],
    ))
    existing_id = manager.get_links_for_seed(first)[0].link_id

    assert manager.update_payoff(payoff_id, linked_seed_ids=[first, second])

    assert manager.get_links_for_seed(first)[0].link_id == existing_id
    second_links = manager.get_links_for_seed(second)
    assert len(second_links) == 1
    assert second_links[0].payoff_id == payoff_id
    assert second in manager.get_payoff(payoff_id).linked_seed_ids


def test_legacy_direct_links_backfill_on_load_without_duplicates(tmp_path):
    state_path = tmp_path / "foreshadow.json"
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="旧版直接关联", chapter_num=12, linked_seed_ids=[seed_id],
    ))
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["links"] = []
    state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    reloaded = ForeshadowingPayoffManager(state_file=state_path)
    links = reloaded.get_links_for_seed(seed_id)
    assert len(links) == 1
    assert links[0].payoff_id == payoff_id

    reloaded.load()
    assert len(reloaded.get_links_for_seed(seed_id)) == 1


def test_update_payoff_removes_link_for_detached_seed(tmp_path):
    manager = _manager(tmp_path)
    first = _seed(manager)
    second = _seed(manager, chapter=2)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="关联后解除", chapter_num=10, linked_seed_ids=[first, second],
    ))

    assert manager.update_payoff(payoff_id, linked_seed_ids=[first])

    assert len(manager.get_links_for_seed(first)) == 1
    assert manager.get_links_for_seed(second) == []
    assert payoff_id not in manager.get_seed(second).linked_payoff_ids


def test_delete_payoff_removes_links_and_pending_references(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="待删除回收", chapter_num=8, linked_seed_ids=[seed_id],
    ))

    assert manager.delete_payoff(payoff_id)

    assert manager.get_links_for_seed(seed_id) == []
    assert payoff_id not in manager._pending_links.get(seed_id, [])
    assert payoff_id not in manager.get_seed(seed_id).linked_payoff_ids


def test_network_counts_isolated_payoff_as_component_and_zero_degree(tmp_path):
    manager = _manager(tmp_path)
    _seed(manager)
    manager.record_payoff(PayoffEvent(description="独立呼应", chapter_num=3))

    network = manager.analyze_foreshadowing_network()

    assert network["total_nodes"] == 2
    assert network["connected_components"] == 2
    assert sorted(network["component_sizes"]) == [1, 1]
    assert network["degree_distribution"]["in_degree"] == {
        "min": 0, "max": 0, "avg": 0.0, "distribution": {"0": 1},
    }


def test_network_degree_average_and_histogram_include_unlinked_seeds(tmp_path):
    manager = _manager(tmp_path)
    linked = _seed(manager, chapter=1)
    _seed(manager, chapter=2)
    manager.record_payoff(PayoffEvent(
        description="只回收第一条", chapter_num=8, linked_seed_ids=[linked],
    ))

    network = manager.analyze_foreshadowing_network()

    out_degree = network["degree_distribution"]["out_degree"]
    assert out_degree["min"] == 0
    assert out_degree["max"] == 1
    assert out_degree["avg"] == 0.5
    assert out_degree["distribution"] == {"0-0": 1, "1-1": 1}
    assert network["isolated_seeds_count"] == 1


def test_network_ignores_dangling_links_and_reports_count(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    payoff_id = manager.record_payoff(PayoffEvent(
        description="真实呼应", chapter_num=3, linked_seed_ids=[seed_id],
    ))
    manager._links["dangling"] = PayoffLink(
        link_id="dangling", seed_id=seed_id, payoff_id="missing-payoff",
    )

    network = manager.analyze_foreshadowing_network()

    assert network["total_links"] == 1
    assert network["ignored_dangling_links"] == 1
    assert network["connected_components"] == 1
    assert network["component_sizes"] == [2]
    assert payoff_id in manager._payoffs
