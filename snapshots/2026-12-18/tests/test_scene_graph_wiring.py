"""P2-5d 场景图盘活接线测试：写入侧（章节提交→场景图 upsert）+ 读取侧（场景轨迹检索）。

红线：全程零 LLM / 零外网（避开 generate_cause_branches）。
"""
import hashlib

from core.chapter_generator import (
    ChapterGenerator,
    _scene_known_names,
    _scene_node_from_update,
)
from core.context_builder import ContextBuilder
from core.scene_graph_manager import SceneGraphManager, scene_task_id_for


def _mgr_at(tmp_path) -> SceneGraphManager:
    """实例化管理器并把持久化目录重定向到 tmp_path（隔离磁盘）。"""
    mgr = SceneGraphManager()
    mgr.scene_dir = str(tmp_path)
    return mgr


# ---------- task_id 文件名安全 / 稳定 ----------

def test_scene_task_id_for_stable_and_safe():
    a = scene_task_id_for(r"C:\proj\我的小说A")
    assert a == scene_task_id_for(r"C:\proj\我的小说A")
    assert not any(ch in a for ch in '\\/:*?"<>|')
    assert a != scene_task_id_for(r"D:\other\我的小说A")  # 同名不同路径应区分


# ---------- query_scenes 过滤 / 排序 / 截断 ----------

def test_query_scenes_filters(tmp_path):
    mgr = _mgr_at(tmp_path)
    mgr.create_scene_graph("t1", [
        {"id": "s1", "title": "山门", "description": "练剑", "chapter": 1,
         "order": 0, "characters": ["李默"], "location": "山门"},
        {"id": "s2", "title": "酒楼", "description": "密谈", "chapter": 2,
         "order": 0, "characters": ["苏晚"], "location": "酒楼"},
        {"id": "s3", "title": "山门夜战", "description": "遇袭", "chapter": 3,
         "order": 1, "characters": ["李默", "苏晚"], "location": "山门"},
    ])
    by_char = mgr.query_scenes("t1", character="李默")
    assert [s["id"] for s in by_char] == ["s1", "s3"]
    by_loc = mgr.query_scenes("t1", location="山门")
    assert {s["id"] for s in by_loc} == {"s1", "s3"}
    by_ch = mgr.query_scenes("t1", chapter=2)
    assert [s["id"] for s in by_ch] == ["s2"]
    limited = mgr.query_scenes("t1", character="李默", limit=1)
    assert [s["id"] for s in limited] == ["s1"]


def test_upsert_scene_normalizes_character_string(tmp_path):
    mgr = _mgr_at(tmp_path)
    mgr.upsert_scene("t_chars", {"id": "s1", "characters": "李默,苏晚"})
    mgr.upsert_scene("t_chars", {"id": "s1", "description": "夜战"})
    scene = mgr.get_scene("t_chars", "s1")
    assert scene is not None
    assert scene["characters"] == ["李默", "苏晚"]
    assert [item["id"] for item in mgr.query_scenes("t_chars", character="苏晚")] == ["s1"]


def test_query_scenes_tolerates_legacy_invalid_chapter(tmp_path):
    mgr = _mgr_at(tmp_path)
    mgr.create_scene_graph("t_bad_chapter", [
        {"id": "s1", "chapter": "bad", "order": 0},
        {"id": "s2", "chapter": 2, "order": 0},
    ])
    rows = mgr.query_scenes("t_bad_chapter")
    assert [item["id"] for item in rows] == ["s1", "s2"]


# ---------- upsert_scene 合并语义 ----------

def test_upsert_scene_merges(tmp_path):
    mgr = _mgr_at(tmp_path)
    task = "t2"
    # 图不存在 → 自动创建
    mgr.upsert_scene(task, {"id": "scene_a", "title": "山门", "description": "初到",
                            "chapter": 1, "characters": ["李默"], "location": "山门"})
    mgr.upsert_scene(task, {"id": "scene_a", "title": "山门", "description": "夜战",
                            "chapter": 3, "characters": ["苏晚"], "location": "山门"})
    scene = mgr.get_scene(task, "scene_a")
    assert scene is not None
    assert scene["description"] == "夜战"
    assert scene["chapter"] == 3
    assert set(scene["characters"]) == {"李默", "苏晚"}
    events = scene["metadata"].get("events")
    assert len(events) == 2
    assert events[0]["chapter"] == 1
    assert events[1]["chapter"] == 3


# ---------- 提取物 → 场景节点 ----------

def test_scene_node_from_update_shapes():
    expected_id = "scene_" + hashlib.sha1("山门".encode()).hexdigest()[:10]
    # 显式 characters
    node = _scene_node_from_update(
        {"scene_name": "山门", "state_change": "护山大阵破损", "characters": ["李默"]},
        2, ["李默", "苏晚"])
    assert node is not None
    assert node["id"] == expected_id
    assert node["chapter"] == 2
    assert node["characters"] == ["李默"]
    # 兜底：known_names 在 name+change 文本命中
    node2 = _scene_node_from_update(
        {"scene_name": "山门", "state_change": "李默在此练剑"}, 2, ["李默", "苏晚"])
    assert node2 is not None
    assert node2["characters"] == ["李默"]
    # 缺参回 None
    assert _scene_node_from_update({"scene_name": "", "state_change": "x"}, 1, []) is None
    assert _scene_node_from_update({"scene_name": "山门", "state_change": ""}, 1, []) is None


def test_scene_node_characters_accepts_delimited_string():
    node = _scene_node_from_update(
        {"scene_name": "山门", "state_change": "两人结盟", "characters": "李默, 苏晚"},
        2, ["李默", "苏晚"],
    )
    assert node is not None
    assert node["characters"] == ["李默", "苏晚"]


def test_scene_known_names_mixed_shapes():
    names = _scene_known_names({"entities": [{"name": "李默"}, "苏晚", {"name": ""}, 7]})
    assert names == ["李默", "苏晚"]


# ---------- _cns_commit_scene_graph 写入侧 ----------

class _StubMgr:
    def __init__(self):
        self.calls = []

    def upsert_scene(self, task_id, scene_data):
        self.calls.append((task_id, scene_data))
        return {"success": True}


class _BoomMgr:
    def upsert_scene(self, *a, **k):
        message = "boom"
        raise RuntimeError(message)


def _gen() -> ChapterGenerator:
    gen = object.__new__(ChapterGenerator)
    gen.log_callback = lambda *a, **k: None
    gen.project_id = "test_proj"
    return gen


def test_cns_commit_scene_graph_stub_manager():
    gen = _gen()
    stub = _StubMgr()
    new_facts = {
        "entities": [{"name": "李默"}, "苏晚"],
        "scene_updates": [
            {"scene_name": "山门", "state_change": "李默练剑", "evidence": "原文"},
            {"scene_name": "", "state_change": "无名场景"},  # 无效跳过
        ],
    }
    count = gen._cns_commit_scene_graph(new_facts, r"C:\proj\小说X", 5, manager=stub)
    assert count == 1
    task_id, node = stub.calls[0]
    assert task_id == scene_task_id_for(r"C:\proj\小说X")
    assert node["chapter"] == 5
    assert "李默" in node["characters"]


def test_cns_commit_scene_graph_swallows_exception():
    gen = _gen()
    facts = {"scene_updates": [{"scene_name": "a", "state_change": "b"}]}
    assert gen._cns_commit_scene_graph(facts, "p", 1, manager=_BoomMgr()) == 0


# ---------- _lfc_scene_trace 读取侧 ----------

class _StubQueryMgr:
    def __init__(self, scenes):
        self.scenes = scenes
        self.queries = []

    def query_scenes(self, task_id, character="", location="", chapter=None, limit=10):
        self.queries.append((task_id, character, limit))
        return self.scenes


def test_lfc_scene_trace_appends_and_queries():
    cb = object.__new__(ContextBuilder)
    cb.log_callback = lambda *a, **k: None
    cb.task_plan = {"project_dir": r"C:\proj\小说X"}
    stub = _StubQueryMgr([{"chapter": 3, "title": "山门", "description": "李默练剑遇袭"}])
    char_texts: list = []
    cb._lfc_scene_trace("李默", char_texts, manager=stub)
    assert char_texts
    assert "场景轨迹" in char_texts[0]
    assert "山门" in char_texts[0]
    assert stub.queries
    assert stub.queries[0][1] == "李默"


def test_lfc_scene_trace_empty_result_no_append():
    cb = object.__new__(ContextBuilder)
    cb.log_callback = lambda *a, **k: None
    cb.task_plan = {"project_dir": r"C:\proj\小说X"}
    char_texts: list = []
    cb._lfc_scene_trace("苏晚", char_texts, manager=_StubQueryMgr([]))
    assert char_texts == []
