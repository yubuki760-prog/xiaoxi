# tests/test_relationship_direction.py
"""关系写入方向性（P3 补强）：文本语义判定谁持有方向性关系类型。

覆盖：
- _relation_direction_type 纯函数：拜师/收徒/是…的X/效忠/认主 等方向语义；
- _ghc_write_one_relationship：「李默拜苏晚为师」写在李默条目，
  应得 source=李默 STUDENT → target=苏晚（而非反向 MENTOR）。
"""
from __future__ import annotations

import core.chapter_generator as cg
from core.chapter_generator import ChapterGenerator, _relation_direction_type


def _generator() -> ChapterGenerator:
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


class _StubGraph:
    """捕获 add_relationship 调用的桩图。"""

    def __init__(self) -> None:
        self.characters: set = set()
        self.calls: list = []

    def character_exists(self, name: str) -> bool:
        return name in self.characters

    def add_character(self, name: str, *args, **kwargs) -> None:
        self.characters.add(name)

    def add_relationship(self, char_a, char_b, rel_type, **kwargs) -> None:
        self.calls.append((char_a, char_b, rel_type, kwargs))


def _entry(content: str, character: str = "李默", target: str = "苏晚") -> dict:
    return {"type": "关系", "character": character, "target": target, "content": content}


# ---- _relation_direction_type 纯函数 ----

def test_direction_apprentice_bows_is_student():
    assert _relation_direction_type("李默", "苏晚", "李默拜苏晚为师") == "student"


def test_direction_takes_apprentice_is_mentor():
    assert _relation_direction_type("李默", "苏晚", "李默收苏晚为徒") == "mentor"


def test_direction_reversed_take_apprentice():
    assert _relation_direction_type("李默", "苏晚", "苏晚收李默为徒") == "student"


def test_direction_is_master_of_role_word():
    assert _relation_direction_type("李默", "苏晚", "李默是苏晚的师父") == "mentor"
    assert _relation_direction_type("李默", "苏晚", "苏晚是李默的师父") == "student"


def test_direction_servant_role_word():
    assert _relation_direction_type("李默", "苏晚", "苏晚是李默的仆人") == "master"
    assert _relation_direction_type("李默", "苏晚", "李默是苏晚的仆人") == "subordinate"


def test_direction_loyalty_verbs():
    assert _relation_direction_type("李默", "苏晚", "李默效忠苏晚") == "subordinate"
    assert _relation_direction_type("李默", "苏晚", "李默认苏晚为主") == "subordinate"


def test_direction_nameless_apprentice_pattern():
    assert _relation_direction_type("李默", "苏晚", "拜苏晚为师") == "student"


def test_direction_undirected_returns_none():
    assert _relation_direction_type("李默", "苏晚", "二人结为道侣") is None
    assert _relation_direction_type("", "苏晚", "李默拜苏晚为师") is None


# ---- 写入侧：边方向 ----

def test_write_bow_to_master_edge_direction():
    from core.character_relationship_graph import RelationshipType

    generator = _generator()
    graph = _StubGraph()
    written = generator._ghc_write_one_relationship(graph, _entry("李默拜苏晚为师"), 3)
    assert written == 1
    char_a, char_b, rel_type, _kw = graph.calls[0]
    assert (char_a, char_b) == ("李默", "苏晚")
    assert rel_type == RelationshipType.STUDENT


def test_write_fallback_undirected_lover():
    from core.character_relationship_graph import RelationshipType

    generator = _generator()
    graph = _StubGraph()
    written = generator._ghc_write_one_relationship(graph, _entry("二人结为道侣"), 3)
    assert written == 1
    _a, _b, rel_type, _kw = graph.calls[0]
    assert rel_type == RelationshipType.LOVER
