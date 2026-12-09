# tests/test_dynamic_kind_registry.py
"""P5-1 动态分类注册表契约测试。

覆盖：slug、四道闸（parent 校验/近义合并/数量上限/生命周期）、命中统计、
locked 保护、持久化与 .bak 回退、无项目目录降级。
"""
import json

from core import dynamic_kind_registry as reg


class TestNormalize:
    def test_kind_id_slug(self):
        assert reg.normalize_kind_id("仪式性 能力跃迁！") == "仪式性_能力跃迁"
        assert reg.normalize_kind_id("") == ""

    def test_default_registry_when_no_project(self):
        registry = reg.load_registry(None)
        assert registry["kinds"] == []
        assert reg.save_registry(registry, None) is False


class TestProposeGates:
    def test_invalid_parent_rejected(self):
        registry = reg.default_registry()
        result = reg.propose_kind(registry, "新能力", "不存在的父类", chapter=5)
        assert result["status"] == "rejected" and result["reason"] == "invalid_parent"

    def test_created_as_candidate(self):
        registry = reg.default_registry()
        result = reg.propose_kind(registry, "仪式性能力跃迁", "character_entry", chapter=5)
        assert result["status"] == "created"
        assert result["kind"]["status"] == "candidate"
        assert result["kind"]["hit_count"] == 1

    def test_similar_merges_into_existing(self):
        registry = reg.default_registry()
        reg.propose_kind(registry, "仪式性能力跃迁", "character_entry", chapter=5)
        result = reg.propose_kind(registry, "仪式性能力跃迁事件", "character_entry", chapter=6)
        assert result["status"] == "merged"
        assert len(registry["kinds"]) == 1
        assert reg.normalize_kind_id("仪式性能力跃迁事件") in result["kind"]["aliases"]

    def test_limit_retires_lowest(self):
        registry = reg.default_registry()
        for index in range(reg.MAX_ACTIVE_KINDS):
            kind = reg._normalize_kind({
                "kind_id": f"k{index}", "display_name": f"能力{index}",
                "parent": "character_entry", "status": "active", "hit_count": index,
            })
            registry["kinds"].append(kind)
        result = reg.propose_kind(registry, "全新能力类别", "character_entry", chapter=9)
        assert result["status"] == "created"
        assert len(reg._live_kinds(registry)) == reg.MAX_ACTIVE_KINDS
        assert registry["kinds"][0]["status"] == "retired"


class TestLifecycle:
    def test_candidate_to_trial_to_active(self):
        registry = reg.default_registry()
        reg.propose_kind(registry, "资源争夺", "character_entry", chapter=5)
        reg.record_hit(registry, "资源争夺", 6)
        assert reg.find_kind(registry, "资源争夺")["status"] == "trial"
        reg.record_hit(registry, "资源争夺", 7)
        assert reg.find_kind(registry, "资源争夺")["status"] == "active"
        assert reg.find_kind(registry, "资源争夺")["hit_count"] == 3

    def test_same_chapter_not_double_counted(self):
        registry = reg.default_registry()
        reg.propose_kind(registry, "资源争夺", "character_entry", chapter=5)
        reg.record_hit(registry, "资源争夺", 5)
        assert reg.find_kind(registry, "资源争夺")["hit_count"] == 1

    def test_retire_stale_skips_locked(self):
        registry = reg.default_registry()
        first = reg.propose_kind(registry, "资源争夺", "character_entry", chapter=1)["kind"]
        second = reg.propose_kind(registry, "势力更迭", "setting_entity", chapter=1)["kind"]
        second["locked"] = True
        retired = reg.retire_stale(registry, current_chapter=1 + reg.TTL_CHAPTERS + 1)
        assert first["kind_id"] in retired
        assert second["kind_id"] not in retired
        assert second["status"] == "candidate"


class TestPersistence:
    def test_roundtrip_and_bak(self, tmp_path):
        registry = reg.default_registry()
        reg.propose_kind(registry, "资源争夺", "character_entry", chapter=5)
        assert reg.save_registry(registry, str(tmp_path)) is True
        loaded = reg.load_registry(str(tmp_path))
        assert reg.find_kind(loaded, "资源争夺") is not None
        # 二次保存生成 .bak
        assert reg.save_registry(loaded, str(tmp_path)) is True
        assert (tmp_path / "system" / "dynamic_kinds.json.bak").is_file()

    def test_corrupted_main_falls_back_to_bak(self, tmp_path):
        system = tmp_path / "system"
        system.mkdir()
        (system / "dynamic_kinds.json").write_text("{坏JSON", encoding="utf-8")
        backup = {"schema_version": 1, "kinds": [{
            "kind_id": "资源争夺", "display_name": "资源争夺", "parent": "character_entry",
            "status": "active", "hit_count": 2,
        }]}
        (system / "dynamic_kinds.json.bak").write_text(json.dumps(backup, ensure_ascii=False), encoding="utf-8")
        loaded = reg.load_registry(str(tmp_path))
        assert reg.find_kind(loaded, "资源争夺") is not None
