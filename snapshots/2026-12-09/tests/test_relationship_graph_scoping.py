# tests/test_relationship_graph_scoping.py
"""P3 关系图：项目级隔离 + 写入闸契约测试。

覆盖：项目间数据隔离与切回恢复、默认目录兜底、关系类型关键词映射、
仅已验证非冲突关系写图、缺 target/非关系类跳过、开关关闭。
"""
import core.chapter_generator as cg_module
from core.chapter_generator import ChapterGenerator
from core.character_relationship_graph import CharacterRelationshipGraph


def _cg():
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


def _relation_entry(**extra):
    entry = {
        "type": "关系",
        "character": "李默",
        "target": "苏晚",
        "content": "李默与苏晚结为同门",
        "evidence": "二人结为同门",
        "chapter_start": 5,
        "link_status": "ok",
    }
    entry.update(extra)
    return entry


class TestProjectIsolation:
    def teardown_method(self):
        CharacterRelationshipGraph.activate_project(None)

    def test_projects_are_isolated_and_restored(self, tmp_path):
        project_a = tmp_path / "proj_a"
        project_b = tmp_path / "proj_b"
        graph = CharacterRelationshipGraph.activate_project(project_a)
        graph.add_character("李默", "李默", "protagonist")
        graph.add_character("苏晚", "苏晚")
        graph.add_relationship("李默", "苏晚", "friend", created_chapter=1)

        graph_b = CharacterRelationshipGraph.activate_project(project_b)
        assert graph_b.get_character_count() == 0

        graph_a = CharacterRelationshipGraph.activate_project(project_a)
        assert graph_a.character_exists("李默")
        assert len(graph_a.get_character_relationships("李默")) == 1

    def test_default_dir_fallback(self):
        graph = CharacterRelationshipGraph.activate_project(None)
        assert graph.get_character_count() >= 0


class TestRelationshipWriteGate:
    def teardown_method(self):
        CharacterRelationshipGraph.activate_project(None)

    def test_writes_verified_relation(self, tmp_path):
        count = _cg()._ghc_write_relationship_edges([_relation_entry()], str(tmp_path), 5)
        assert count == 1
        graph = CharacterRelationshipGraph.activate_project(str(tmp_path))
        assert graph.character_exists("李默") and graph.character_exists("苏晚")
        assert len(graph.get_character_relationships("李默")) == 1

    def test_student_keyword_maps_to_student_type(self, tmp_path):
        entry = _relation_entry(content="李默拜苏晚为师，成为其弟子")
        _cg()._ghc_write_relationship_edges([entry], str(tmp_path), 5)
        graph = CharacterRelationshipGraph.activate_project(str(tmp_path))
        rels = graph.get_character_relationships("李默")
        assert rels and rels[0]["edge"].get("rel_type") == "STUDENT"

    def test_skips_conflict_relation(self, tmp_path):
        assert _cg()._ghc_write_relationship_edges(
            [_relation_entry(link_status="conflict")], str(tmp_path), 5
        ) == 0

    def test_skips_non_relation_entry(self, tmp_path):
        assert _cg()._ghc_write_relationship_edges(
            [_relation_entry(type="成长")], str(tmp_path), 5
        ) == 0

    def test_skips_missing_target(self, tmp_path):
        assert _cg()._ghc_write_relationship_edges(
            [_relation_entry(target="")], str(tmp_path), 5
        ) == 0

    def test_switch_off_skips_write(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_RELATION_GRAPH_WRITE_ENABLED", False)
        assert _cg()._ghc_write_relationship_edges([_relation_entry()], str(tmp_path), 5) == 0
