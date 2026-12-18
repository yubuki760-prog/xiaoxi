"""大纲约束包必须在有限预算内保留高价值世界规则。"""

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


def test_high_value_world_rule_survives_large_low_priority_cards_in_rendered_packet():
    manager = _Manager()
    low = _card("书名", "other", 0.3, "雨夜修件人")
    low["raw_fields"]["huge"] = "y" * 12000
    rule = _card(
        "算法熵增税",
        "rule",
        0.8,
        "未遂犯罪阻断记录会扣除社会安全信用点，阈值后进入全景观测模式。",
        conflicts=["主角发现被篡改的公共医疗记录是预测犯罪的数据源头。"],
    )
    packet = manager._assemble_outline_packet(
        {"title": "雨夜修件人", "core_details": []},
        {"setting_cards": [low, rule], "deep_settings": []},
        {},
        {},
        {},
        [],
        [],
        ["里层设定不得提前剧透"],
    )
    rendered = packet["_rendered"]
    assert "算法熵增税" in rendered
    assert "公共医疗记录" in rendered
    assert "全景观测模式" in rendered
    assert "raw_fields" not in rendered
    assert len(rendered) <= 9500


def test_resolve_setting_ledger_prefers_fresh_over_stale_plan_snapshot(tmp_path):
    # GI-20261216-231700：设定变更只更新磁盘总账，plan 内快照陈旧时不得覆盖新态
    import json
    import os

    proj = str(tmp_path / "proj_fresh")
    os.makedirs(os.path.join(proj, "system"), exist_ok=True)
    fresh = {"BASE_AUTH_ABILITY": {"abilities": {"回响": {"name": "回响"}}}}
    stale = {"BASE_AUTH_ABILITY": {"abilities": {"起始": {"name": "起始"}}}}
    with open(os.path.join(proj, "system", "setting_ledger.json"), "w", encoding="utf-8") as f:
        json.dump(fresh, f, ensure_ascii=False)

    manager = _Manager()
    resolved = manager._resolve_setting_ledger({"setting_ledger": stale}, {}, proj)

    assert "回响" in resolved["BASE_AUTH_ABILITY"]["abilities"]
    assert "起始" not in resolved["BASE_AUTH_ABILITY"]["abilities"]


def test_resolve_setting_ledger_keeps_snapshot_without_project():
    manager = _Manager()
    snapshot = {"A": {"abilities": {"x": {"name": "x"}}}}

    resolved = manager._resolve_setting_ledger({"setting_ledger": snapshot}, {}, "")

    assert resolved == snapshot


def test_resolve_setting_ledger_falls_back_to_snapshot_when_no_disk_ledger(tmp_path):
    # 历史大纲/无总账兜底：磁盘不可读时 plan 内快照仍生效
    import os

    proj = str(tmp_path / "proj_no_ledger")
    os.makedirs(proj, exist_ok=True)
    snapshot = {"B": {"abilities": {"y": {"name": "y"}}}}

    manager = _Manager()
    resolved = manager._resolve_setting_ledger({"setting_ledger": snapshot}, {}, proj)

    assert resolved == snapshot


def test_resolve_setting_ledger_project_plan_snapshot_only_when_task_plan_empty():
    manager = _Manager()
    task_snap = {"T": {"abilities": {"t": {"name": "t"}}}}
    plan_snap = {"P": {"abilities": {"p": {"name": "p"}}}}

    resolved = manager._resolve_setting_ledger({}, {"setting_ledger": plan_snap}, "")

    assert resolved == plan_snap
    resolved2 = manager._resolve_setting_ledger({"setting_ledger": task_snap}, {"setting_ledger": plan_snap}, "")
    assert resolved2 == task_snap
