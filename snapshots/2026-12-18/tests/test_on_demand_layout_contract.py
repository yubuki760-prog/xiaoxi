"""契约：目录按需生成（线A 架构重构 · 2026-12-02 用户指令）。

用户指令：目录/设定禁止"根据预设直接堆放"，改为
"先分析话语→根据需要实时生成设定→按设定种类动态分类建目录"。
四病灶收口契约：
  1. ensure_full_tree 只建权威骨架，不再预建 03_设定 分类子目录、01_大纲 分类子目录、
     02_章节 章节目录（传 total_chapters 也不预建）；
  2. 设定分类目录走 ProjectLayout.ensure_setting_category_dir(kind) 按需建（幂等）；
  3. 章节目录走 ProjectLayout.ensure_chapter_workspace(n) 按需建（含 revisions）；
  4. 完整性检查语义反转：空目录 = E_EMPTY_PRECREATE 红灯（预堆铁证）；
     动态分类目录含实质产物（.json/.md）= 合法；仅杂物（如孤 .txt）仍判 E_SETTING_JUNK。
"""
import importlib.util
import inspect
import json
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from core.project_layout import ProjectLayout

_TOOL_PATH = os.path.join(_ROOT, "tools", "project_integrity_check.py")


def _load_checker():
    spec = importlib.util.spec_from_file_location("project_integrity_check", _TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ────────────── 1. ensure_full_tree 不预堆分类子目录/章节目录 ──────────────

def test_full_tree_creates_no_preset_subdirs(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_full_tree({"total_chapters": 3})
    setting_sub = os.listdir(os.path.join(str(tmp_path), "03_设定"))
    assert setting_sub == [], f"03_设定 不得预建分类子目录，实际: {setting_sub}"
    outline_sub = os.listdir(os.path.join(str(tmp_path), "01_大纲"))
    assert outline_sub == [], f"01_大纲 不得预建分类子目录，实际: {outline_sub}"
    chapter_sub = os.listdir(os.path.join(str(tmp_path), "02_章节"))
    assert chapter_sub == [], f"02_章节 不得预建章节目录，实际: {chapter_sub}"


def test_full_tree_keeps_authoritative_skeleton(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_full_tree({})
    for sub in ("01_大纲", "02_章节", "03_设定", "04_正文", "05_笔记",
                "06_导出", "07_素材", "99_备份", "system", "logs"):
        assert os.path.isdir(os.path.join(str(tmp_path), sub)), f"骨架目录缺失: {sub}"


# ────────────── 2. 按需入口（幂等 + 防路径逃逸） ──────────────

def test_ensure_setting_category_dir_on_demand_idempotent(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_base_tree()
    d = layout.ensure_setting_category_dir("角色卡")
    assert os.path.isdir(d)
    assert d == os.path.join(str(tmp_path), "03_设定", "角色卡")
    d2 = layout.ensure_setting_category_dir("角色卡")
    assert d2 == d, "按需入口必须幂等"
    assert not os.path.isdir(os.path.join(str(tmp_path), "03_设定", "反派敌人")), \
        "未请求的种类不得创建"


def test_ensure_setting_category_dir_rejects_path_escape(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    for bad in ("../evil", "a/b", "..\\evil", ""):
        with pytest.raises(ValueError):
            layout.ensure_setting_category_dir(bad)


def test_ensure_chapter_workspace_on_demand(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_base_tree()
    d = layout.ensure_chapter_workspace(3)
    assert os.path.isdir(os.path.join(d, "revisions"))
    assert d == layout.chapter_dir(3)
    assert not os.path.isdir(layout.chapter_dir(2)), "未请求的章节不得创建"


# ────────────── 3. 完整性检查语义反转 ──────────────

def _minimal_project(tmp_path, name="都市_作品_abc123def456"):
    proj = os.path.join(str(tmp_path), name)
    os.makedirs(os.path.join(proj, "03_设定"), exist_ok=True)
    os.makedirs(os.path.join(proj, "02_章节"), exist_ok=True)
    plan = {"title": "测试书", "chapter_count": 2, "words_per_chapter": 3000,
            "project_name": "测试书", "genre": "都市", "total_words": 6000,
            "status": "planned"}
    with open(os.path.join(proj, "project_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False)
    return proj


def _codes(result):
    return [e["code"] for e in result["errors"]]


def test_integrity_flags_empty_preset_dir_as_precreate(tmp_path):
    proj = _minimal_project(tmp_path)
    os.makedirs(os.path.join(proj, "03_设定", "角色卡"))  # 空目录 = 预堆铁证
    checker = _load_checker()
    assert "E_EMPTY_PRECREATE" in _codes(checker.check_project(proj))


def test_integrity_flags_empty_chapter_dir_as_precreate(tmp_path):
    proj = _minimal_project(tmp_path)
    os.makedirs(os.path.join(proj, "02_章节", "第003章"))  # 空章节目录 = 预堆铁证
    checker = _load_checker()
    assert "E_EMPTY_PRECREATE" in _codes(checker.check_project(proj))


def test_integrity_accepts_dynamic_category_with_artifacts(tmp_path):
    proj = _minimal_project(tmp_path)
    wk = os.path.join(proj, "03_设定", "world_knowledge")  # 动态分类（非白名单）
    os.makedirs(wk)
    with open(os.path.join(wk, "world.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "世界观条目", "content": "实质设定内容"}, f, ensure_ascii=False)
    checker = _load_checker()
    codes = _codes(checker.check_project(proj))
    assert "E_SETTING_JUNK" not in codes, f"含实质产物的动态分类目录应合法，codes={codes}"
    assert "E_EMPTY_PRECREATE" not in codes


def test_world_knowledge_runtime_dir_with_json_is_not_junk(tmp_path):
    proj = _minimal_project(tmp_path)
    wk = os.path.join(proj, "03_设定", "world_knowledge")
    os.makedirs(wk)
    with open(os.path.join(wk, "knowledge_graph.json"), "w", encoding="utf-8") as f:
        json.dump({"nodes": [], "edges": []}, f, ensure_ascii=False)
    checker = _load_checker()

    codes = _codes(checker.check_project(proj))

    assert "E_SETTING_JUNK" not in codes
    assert "E_EMPTY_PRECREATE" not in codes


def test_integrity_txt_only_foreign_dir_still_junk(tmp_path):
    proj = _minimal_project(tmp_path)
    junk = os.path.join(proj, "03_设定", "杂七杂八")
    os.makedirs(junk)
    with open(os.path.join(junk, "note.txt"), "w", encoding="utf-8") as f:
        f.write("随手笔记\n")
    checker = _load_checker()
    assert "E_SETTING_JUNK" in _codes(checker.check_project(proj)), \
        "仅杂物文件的非白名单目录仍须判 E_SETTING_JUNK"


# ────────────── 4. 章纲落位：01_大纲/章节大纲/（批2，不再借 02_章节） ──────────────

class _OutlineStub:
    """OutlineManager._write_chapter_outline_file 的最小自承载桩（不引 LLM 依赖）。"""

    def __init__(self):
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _atomic_write_text(self, path, content):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


def _write_outline_files(project_dir, count=3):
    from core.outline_manager import OutlineManager
    stub = _OutlineStub()
    for idx in range(1, count + 1):
        OutlineManager._write_chapter_outline_file(
            stub, project_dir, idx, {"title": f"第{idx}章", "summary": "概要"})
    return stub


def test_chapter_outline_lands_in_outline_dir_not_chapters(tmp_path):
    """写章纲不得建 02_章节/第NNN章（40 章大纲被误判正文的病灶根治），统一落 01_大纲/章节大纲/。"""
    proj = str(tmp_path)
    os.makedirs(os.path.join(proj, "02_章节"), exist_ok=True)
    os.makedirs(os.path.join(proj, "01_大纲"), exist_ok=True)
    _write_outline_files(proj, count=3)
    assert os.listdir(os.path.join(proj, "02_章节")) == [], \
        "写章纲不得在 02_章节 产生章节目录"
    outline_dir = os.path.join(proj, "01_大纲", "章节大纲")
    names = sorted(os.listdir(outline_dir))
    assert names == ["chapter_01.txt", "chapter_02.txt", "chapter_03.txt"], \
        f"章纲应落 01_大纲/章节大纲/，实际: {names}"


def test_chapter_outline_content_keeps_title_summary(tmp_path):
    proj = str(tmp_path)
    _write_outline_files(proj, count=1)
    path = os.path.join(proj, "01_大纲", "章节大纲", "chapter_01.txt")
    text = open(path, encoding="utf-8").read()
    assert "第1章" in text and "概要" in text


def test_chapter_generation_precreate_goes_through_on_demand_entry():
    """写正文预创建章节目录必须收口 ProjectLayout.ensure_chapter_workspace，禁散落 makedirs。"""
    from core.chapter_generator import ChapterGenerator

    implementation = inspect.getmodule(ChapterGenerator._ghc_call_llm)
    src = inspect.getsource(implementation)
    assert "ensure_chapter_workspace(" in src, \
        "章节生成预创建目录必须走 ensure_chapter_workspace 收口"
    assert 'os.path.join(safe_task_plan["project_dir"], "02_章节"' not in src, \
        "章节生成不得散落 makedirs 02_章节 章节目录"


def test_progress_tracker_legacy_chapter_outline_fallback_retained():
    """旧工程 02_章节/第NNN章/chapter_N.txt 读取 fallback 保留（只读兼容，永不动旧数据）。"""
    src = open(os.path.join(_ROOT, "core", "progress_tracker.py"), encoding="utf-8").read()
    assert 'f"chapter_{chapter_num}.txt"' in src, \
        "progress_tracker 旧工程章纲/正文候选路径 fallback 不得删除"


# ────────────── 5. 设定分类 mkdir 收口（批3，统一走 ensure_setting_category_dir） ──────────────

def _spy_category_dir(monkeypatch):
    """spy ProjectLayout.ensure_setting_category_dir：记录 kind 并保持原行为。"""
    from core.project_layout import ProjectLayout
    calls = []
    orig = ProjectLayout.ensure_setting_category_dir

    def spy(self, kind):
        calls.append(kind)
        return orig(self, kind)

    monkeypatch.setattr(ProjectLayout, "ensure_setting_category_dir", spy)
    return calls


def test_setting_trackers_route_through_on_demand_entry(tmp_path, monkeypatch):
    """事件追踪/记忆图谱/milestones/card_processing 建目录必须收口 ensure_setting_category_dir。"""
    calls = _spy_category_dir(monkeypatch)
    from core.event_tracker import EventTracker
    from core.memory_graph import MemoryGraph
    from core.milestone_tracker import MilestoneTracker
    from core.setting_card_processor import SettingCardProcessor
    proj = str(tmp_path)
    EventTracker(proj)
    MemoryGraph(proj)
    MilestoneTracker(proj)
    SettingCardProcessor(proj)
    assert set(calls) >= {"事件追踪", "记忆图谱", "milestones", "card_processing"}, \
        f"子系统目录未收口 ensure_setting_category_dir: {calls}"


def test_setting_card_category_save_routes_through_on_demand_entry(tmp_path, monkeypatch):
    """设定卡片按语义分类落盘建目录必须收口 ensure_setting_category_dir（写哪类建哪类）。"""
    calls = _spy_category_dir(monkeypatch)
    from core.setting_card_manager import SettingCardManager
    setting_dir = tmp_path / "03_设定"
    mgr = SettingCardManager.__new__(SettingCardManager)
    mgr._save_card_by_category(
        {"entity_type": "character", "name": "主角", "summary": "测试卡"}, "001_主角", setting_dir)
    assert calls, "设定卡片分类落盘未收口 ensure_setting_category_dir"
    assert (setting_dir / calls[0]).is_dir(), f"分类目录未按需创建: {calls}"
