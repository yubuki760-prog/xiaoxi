"""大纲约束包边角：用户约束占位、元指令隔离与坏卡片容错（自 test_outline_constraint_packet 外移）。"""

from __future__ import annotations

from core.outline_constraint_mixin import OutlineConstraintMixin


class _Manager(OutlineConstraintMixin):
    def _log(self, msg: str, level: str = "INFO") -> None:
        return None

    def _compact_for_prompt(self, value, max_chars=7000):
        import json

        text = json.dumps(value, ensure_ascii=False, indent=2)
        if len(text) > max_chars:
            return text[:max_chars] + "\n...（已截断）"
        return text

    def _collect_integrity_guardrail(self, task_plan, setting_ledger):
        return {"conflicts": [], "warnings": []}


def _card(name: str, entity_type: str, importance: float, summary: str, **detail):
    return {
        "name": name,
        "entity_type": entity_type,
        "importance": importance,
        "summary": summary,
        "detail": {"summary": summary, **detail},
        "consistency_rules": [f"{name}不得被覆盖"],
        "raw_fields": {"huge": "x" * 4000},
    }


def test_surface_user_constraints_are_not_crowded_out_by_cards():
    manager = _Manager()
    cards = [_card(f"设定{i}", "other", 0.3, "普通设定" * 100) for i in range(5)]
    packet = manager._assemble_outline_packet(
        {"title": "书", "core_details": ["主角必须主动查证"]},
        {"setting_cards": cards, "deep_settings": []},
        {},
        {},
        {},
        ["冷面神探"],
        [],
        ["里层设定不得提前剧透"],
    )
    assert "冷面神探" in packet["_rendered"]
    assert "主角必须主动查证" in packet["_rendered"]


def test_authoring_meta_never_enters_outline_contract_or_setting_cards():
    from core.reasoning_engine import extract_setting_facts

    meta_card = _card(
        "【用户钦定】真相和人物由系统生成", "other", 0.95,
        "【用户钦定】真相和人物由系统生成",
    )
    rule = _card(
        "算法熵增税", "rule", 0.9,
        "城市预测系统依据阻断记录扣除信用点。",
    )
    task_plan = {
        "title": "雨夜修件人",
        "idea": "旧物修复师发现案件线索；真相和人物由系统生成",
        "core_details": [
            "【用户钦定】真相和人物由系统生成",
            "主角沈砚秋是旧物修复师",
        ],
    }
    ledger = {"setting_cards": [meta_card, rule], "deep_settings": []}
    manager = _Manager()
    packet = manager._assemble_outline_packet(task_plan, ledger, {}, {}, {}, [], [], [])

    rendered = packet["_rendered"]
    facts = "\n".join(extract_setting_facts(packet))
    assert "真相和人物由系统生成" not in rendered
    assert "真相和人物由系统生成" not in facts
    assert "主角沈砚秋是旧物修复师" in rendered
    assert "算法熵增税" in rendered
    assert "城市预测系统依据阻断记录扣除信用点" in rendered
    assert "旧物修复师发现案件线索" in task_plan["idea"]


def test_malformed_surface_and_deep_settings_do_not_abort_packet_or_facts():
    manager = _Manager()
    packet = manager._assemble_outline_packet(
        {"title": "书", "core_details": []},
        {"surface_settings": 123, "deep_settings": {"bad": True}},
        {}, {}, {}, [], [], [],
    )

    assert packet["surface_settings"] == []
    assert packet["deep_settings"] == []
    assert manager._collect_ledger_facts(packet) == []


def test_ledger_fact_collection_tolerates_non_list_and_malformed_cards():
    manager = _Manager()

    facts = manager._collect_ledger_facts({
        "setting_cards": 123,
        "surface_settings": ["表层事实", None, 42],
        "deep_settings": {"bad": True},
    })

    assert facts == ["表层事实", "42"]
