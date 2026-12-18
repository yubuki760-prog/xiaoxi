"""同一历史重复合并不得重复写设定台账，也不得就地修改调用方 spec。"""
from __future__ import annotations

from core.ai_controller_history_helpers import _merge_dynamic_history_settings


def _dynamic():
    item = {
        "content": "主角沈烬使用记忆税",
        "category": "角色设定",
        "evidence": "history[0]",
        "confidence": 0.95,
    }
    return {
        "all_extracted_settings": [item],
        "active_settings": [item],
        "superseded_settings": [],
        "dynamic_setting_groups": [],
    }


def test_merge_is_idempotent_and_does_not_mutate_input():
    spec = {"core_details": [], "setting_ledger": {"surface_settings": []}}
    first = _merge_dynamic_history_settings(spec, _dynamic())
    second = _merge_dynamic_history_settings(first, _dynamic())

    assert len(first["setting_ledger"]["surface_settings"]) == 1
    assert len(second["setting_ledger"]["surface_settings"]) == 1
    assert len(second["core_details"]) == 1
    assert spec == {"core_details": [], "setting_ledger": {"surface_settings": []}}


def test_merge_preserves_unrelated_existing_surface_rows():
    existing = {"content": "既有设定", "evidence": "manual"}
    spec = {"setting_ledger": {"surface_settings": [existing]}}
    merged = _merge_dynamic_history_settings(spec, _dynamic())
    assert merged["setting_ledger"]["surface_settings"][0] is existing
    assert len(merged["setting_ledger"]["surface_settings"]) == 2
