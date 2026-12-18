# tests/test_character_timeline_model.py
"""P2-1 角色动态档案数据层契约测试。

覆盖：条目归一（含 evolution_log 旧形态）、生命周期状态推导（损毁/寻回/升级）、
跨期继承、conflict/duplicate 判定（bigram + 谱系豁免）、区间合并、裁剪保护、
快照（按章过滤/未了因果）、按需检索、flashback/dangling 标记透传。
"""
from core.character_timeline_entries import (
    build_snapshot,
    conflict_entries,
    inherit_stage_assets,
    merge_intervals,
    normalize_entries,
    normalize_entry,
    normalize_lifecycle,
    resolve_asset_status,
    retrieve_related,
    trim_entries,
)


class TestNormalizeEntry:
    def test_basic_defaults(self):
        entry = normalize_entry(
            {"type": "关系", "content": "李默与苏晚结为同门", "character": "李默", "chapter_start": 5}
        )
        assert entry["chapter_start"] == 5
        assert entry["chapter_end"] == 5
        assert entry["source"] == "seed"
        assert entry["link_status"] == "ok"
        assert entry["targets"] == []
        assert entry["is_flashback"] is False

    def test_legacy_evolution_log_form(self):
        entry = normalize_entry(
            {"chapter": 7, "type": "成长", "content": "失去右臂", "timestamp": "2026-01-01T00:00:00"}
        )
        assert entry["chapter_start"] == 7 and entry["chapter_end"] == 7
        assert entry["content"] == "失去右臂"
        # note 键兼容（ai_controller 历史写法）
        assert normalize_entry({"chapter": 3, "note": "被逐出师门"})["content"] == "被逐出师门"

    def test_requires_content(self):
        assert normalize_entry({"chapter": 5}) is None
        assert normalize_entry("not a dict") is None
        assert normalize_entry(None) is None

    def test_keeps_flashback_and_link_status(self):
        entry = normalize_entry(
            {"content": "回忆少年时", "chapter_start": 30, "is_flashback": True, "link_status": "dangling"}
        )
        assert entry["is_flashback"] is True
        assert entry["link_status"] == "dangling"

    def test_chapter_end_not_before_start(self):
        entry = normalize_entry({"content": "x", "chapter_start": 9, "chapter_end": 4})
        assert entry["chapter_end"] == 9


class TestNormalizeContainers:
    def test_accepts_dict_list_and_none(self):
        raw = {"entries": [{"content": "甲", "chapter_start": 1}, {"chapter": 2, "content": "乙"}]}
        assert len(normalize_entries(raw)) == 2
        assert len(normalize_entries([{"content": "甲", "chapter_start": 1}])) == 1
        assert normalize_entries(None) == []


class TestLifecycle:
    def test_normalize_maps_cn_status_and_drops_invalid(self):
        events = normalize_lifecycle(
            [
                {"asset": "青锋剑", "kind": "weapon", "chapter": 12, "status": "损毁", "reason": "崩断"},
                {"asset": "", "chapter": 3, "status": "lost"},
                {"asset": "御风术", "chapter": 5, "status": "不存在的状态"},
            ]
        )
        assert len(events) == 1
        assert events[0]["status"] == "destroyed"
        assert events[0]["chapter"] == 12
        assert events[0]["reason"] == "崩断"

    def test_active_without_events(self):
        state = resolve_asset_status("青锋剑", [], 5)
        assert state["active"] is True and state["status"] == "active"

    def test_destroyed_respects_chapter(self):
        events = [{"asset": "青锋剑", "status": "destroyed", "chapter": 12, "reason": "崩断"}]
        assert resolve_asset_status("青锋剑", events, 10)["active"] is True
        state = resolve_asset_status("青锋剑", events, 12)
        assert state["active"] is False and state["reason"] == "崩断"

    def test_reforge_restores_active(self):
        events = [
            {"asset": "青锋剑", "status": "destroyed", "chapter": 12},
            {"asset": "青锋剑", "status": "reforge", "chapter": 20},
        ]
        assert resolve_asset_status("青锋剑", events, 19)["active"] is False
        assert resolve_asset_status("青锋剑", events, 21)["active"] is True

    def test_upgraded_keeps_replacement(self):
        events = [{"asset": "青锋剑", "status": "upgraded", "chapter": 15, "replaced_by": "玄铁重剑"}]
        state = resolve_asset_status("青锋剑", events, 15)
        assert state["active"] is False and state["replaced_by"] == "玄铁重剑"


class TestInheritStageAssets:
    def test_inherits_active_and_drops_destroyed(self):
        prev = {"weapons": ["青锋剑", "断刃"], "skills": ["御风术"]}
        events = [{"asset": "青锋剑", "status": "destroyed", "chapter": 12}]
        inherited = inherit_stage_assets(prev, events, chapter=15)
        assert inherited["weapons"] == ["断刃"]
        assert inherited["skills"] == ["御风术"]

    def test_before_destruction_keeps_all(self):
        prev = {"weapons": ["青锋剑"], "skills": []}
        events = [{"asset": "青锋剑", "status": "destroyed", "chapter": 12}]
        assert inherit_stage_assets(prev, events, chapter=10)["weapons"] == ["青锋剑"]


class TestConflictEntries:
    def test_detects_contradiction(self):
        existing = [
            {"type": "因果", "content": "断联起因是信号突发丢失", "character": "李默", "chapter_start": 1}
        ]
        new = [{"type": "因果", "content": "断联起因是中继器故障需维修", "character": "李默", "chapter_start": 2}]
        result = conflict_entries(new, existing)
        assert len(result) == 1 and result[0]["kind"] == "conflict"

    def test_no_false_positive_on_distinct_events(self):
        existing = [{"type": "成长", "content": "李默拜入青云门", "character": "李默", "chapter_start": 1}]
        new = [{"type": "成长", "content": "李默习得御风术", "character": "李默", "chapter_start": 2}]
        assert conflict_entries(new, existing) == []

    def test_marks_duplicate(self):
        existing = [{"type": "关系", "content": "李默与苏晚结为同门", "character": "李默", "chapter_start": 3}]
        new = [{"type": "关系", "content": "李默与苏晚结为同门", "character": "李默", "chapter_start": 3}]
        assert conflict_entries(new, existing)[0]["kind"] == "duplicate"

    def test_requires_same_type(self):
        existing = [{"type": "因果", "content": "断联起因是信号丢失", "character": "李默", "chapter_start": 1}]
        new = [{"type": "经历", "content": "断联起因是信号丢失", "character": "李默", "chapter_start": 2}]
        assert conflict_entries(new, existing) == []

    def test_lineage_not_conflict(self):
        existing = [
            {"type": "成长", "content": "青锋剑崩断后成为断剑", "character": "李默", "chapter_start": 12}
        ]
        new = [{"type": "成长", "content": "青锋剑断裂后重铸为玄铁重剑", "character": "李默", "chapter_start": 16}]
        lifecycle = [{"asset": "青锋剑", "status": "upgraded", "chapter": 12, "replaced_by": "玄铁重剑"}]
        # 无谱系信息时共享双字片段→判冲突
        assert conflict_entries(new, existing)[0]["kind"] == "conflict"
        # 有谱系信息→豁免
        assert conflict_entries(new, existing, lifecycle) == []


class TestMergeIntervals:
    def test_combines_adjacent_same_topic(self):
        entries = [
            {"type": "成长", "content": "苦修剑法", "character": "李默", "chapter_start": 5, "chapter_end": 6},
            {"type": "成长", "content": "剑法小成", "character": "李默", "chapter_start": 7, "chapter_end": 8},
        ]
        merged = merge_intervals(entries)
        assert len(merged) == 1
        assert merged[0]["chapter_start"] == 5 and merged[0]["chapter_end"] == 8
        assert "苦修剑法" in merged[0]["content"] and "剑法小成" in merged[0]["content"]

    def test_keeps_canon_and_detail_unmerged(self):
        entries = [
            {"type": "成长", "content": "关键觉醒", "character": "李默", "chapter_start": 5, "source": "canon"},
            {"type": "成长", "content": "继续修炼", "character": "李默", "chapter_start": 6},
        ]
        assert len(merge_intervals(entries)) == 2

    def test_different_character_not_merged(self):
        entries = [
            {"type": "成长", "content": "甲成长", "character": "甲", "chapter_start": 5},
            {"type": "成长", "content": "乙成长", "character": "乙", "chapter_start": 6},
        ]
        assert len(merge_intervals(entries)) == 2

    def test_same_chapter_events_not_merged(self):
        """同章多条事件永不合并（保护条目粒度）。"""
        entries = [
            {"type": "成长", "content": "本章事件甲", "character": "李默", "chapter_start": 5},
            {"type": "成长", "content": "本章事件乙", "character": "李默", "chapter_start": 5},
        ]
        assert len(merge_intervals(entries)) == 2


class TestTrimEntries:
    def test_protects_canon_and_earliest(self):
        entries = [
            {"type": "成长", "content": f"事件{i}", "character": "李默", "chapter_start": i}
            for i in range(1, 201)
        ]
        entries[100]["source"] = "canon"
        kept, archived = trim_entries(entries, max_n=120)
        assert len(kept) == 120
        assert any(e["source"] == "canon" for e in kept)
        assert kept[0]["chapter_start"] in (1, 2, 3)
        assert len(kept) + len(archived) == 200
        assert kept[-1]["chapter_start"] == 200

    def test_no_trim_when_under_limit(self):
        entries = [{"type": "成长", "content": "x", "character": "李默", "chapter_start": 1}]
        kept, archived = trim_entries(entries, max_n=120)
        assert len(kept) == 1 and archived == []


class TestSnapshot:
    def test_respects_chapter_and_fields(self):
        entries = [
            {"type": "成长", "content": "筑基成功", "character": "李默", "chapter_start": 3},
            {"type": "性格", "content": "变得多疑", "character": "李默", "chapter_start": 7},
            {"type": "成长", "content": "结丹", "character": "李默", "chapter_start": 12},
        ]
        snap = build_snapshot(entries, chapter=8)
        assert snap["growth"]["content"] == "筑基成功"
        assert snap["personality"]["content"] == "变得多疑"
        assert all(e["chapter_start"] <= 8 for e in snap["recent"])

    def test_unresolved_causes(self):
        entries = [
            {"type": "因果", "content": "断联起因之谜未解", "character": "李默", "chapter_start": 2},
            {
                "type": "因果",
                "content": "断联起因之谜已查明解决",
                "character": "李默",
                "chapter_start": 9,
                "resolved": True,
            },
        ]
        assert len(build_snapshot(entries, chapter=5)["unresolved_causes"]) == 1
        assert build_snapshot(entries, chapter=10)["unresolved_causes"] == []

    def test_names_filter(self):
        entries = [
            {"type": "成长", "content": "甲成长", "character": "甲", "chapter_start": 1},
            {"type": "成长", "content": "乙成长", "character": "乙", "chapter_start": 1},
        ]
        snap = build_snapshot(entries, chapter=5, names=["乙"])
        assert snap["growth"]["content"] == "乙成长"


class TestRetrieveRelated:
    def test_hits_name_and_filters_future(self):
        entries = [
            {"type": "经历", "content": "李默夺得青锋剑", "character": "李默", "chapter_start": 4},
            {"type": "经历", "content": "李默闭关", "character": "李默", "chapter_start": 20},
        ]
        hits = retrieve_related(entries, "李默握紧青锋剑", chapter=10)
        assert len(hits) == 1 and "青锋剑" in hits[0]["content"]

    def test_empty_query_returns_empty(self):
        entries = [{"type": "经历", "content": "李默夺得青锋剑", "character": "李默", "chapter_start": 4}]
        assert retrieve_related(entries, "", chapter=10) == []
