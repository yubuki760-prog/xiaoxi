"""事实候选构造器由聚合模块与检测器共享，但不反向依赖聚合模块。"""


def test_fact_finding_contract_is_shared_without_aggregate_import():
    from core import book_narrative_candidates as aggregate
    from core import fact_candidate_contract as contract
    from core.character_timeline_entries import incident_date_candidates
    from core.setting_consistency_auditor import amount_revision_candidates

    assert aggregate.fact_finding is contract.fact_finding
    assert callable(incident_date_candidates)
    assert callable(amount_revision_candidates)
