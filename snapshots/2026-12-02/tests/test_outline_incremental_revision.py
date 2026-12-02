"""回归契约：大纲增量修订（NovelRevisionManager）。

锁定 2026-10-19 根因修复的行为：
1. 目标定位——「第N章」→ 单章；「第N卷」→ 该卷全部章节；模糊指代（"大纲第二点"）→ 全书主干；
2. 章节增量修订——只改目标章节，非目标章节**逐字保留**（连默认键都不新增）；
3. 主干修订——写入 master_outline_ref，章节完全不动；
4. 任一批次 LLM 返回无效 → 整体失败，原大纲不变（禁止假成功/数据破坏）。

LLM 全程以 mock 注入，不加载模型、不联网。
"""
from core.novel_revision_manager import NovelRevisionManager

MARK = "回归标记词"


def _outline():
    return {
        "title": "雾隐长街",
        "genre": "都市悬疑",
        "total_chapters": 3,
        "chapters": [
            {"chapter_num": 1, "title": "雨夜", "summary": "主角入职。", "volume_num": 1},
            {"chapter_num": 2, "title": "第零号工位", "summary": "规则初现。", "volume_num": 1},
            {"chapter_num": 3, "title": "回滚", "summary": "第一次回滚。", "volume_num": 2},
        ],
        "_hierarchical_meta": {
            "master_outline_ref": {
                "core_conflict": {"main_conflict": "主角与系统对抗", "antagonist": "测试系统"},
                "thematic_arc": {"core_theme": "规则与人性的冲突"},
            }
        },
    }


def test_target_locating():
    m = NovelRevisionManager()
    base = _outline()
    assert m._plan_outline_revision(base, "请修改第二章，把雨夜改成雪夜") == {
        "kind": "chapters", "basis": "explicit_chapter", "indexes": [1], "chapter_nums": [2]}
    vol = m._plan_outline_revision(base, "请修改第二卷的走向")
    assert vol["kind"] == "chapters" and vol["indexes"] == [2]
    fuzzy = m._plan_outline_revision(base, f"请修改大纲，把大纲第二点改成「主角是{MARK}」")
    assert fuzzy["kind"] == "master" and fuzzy["indexes"] == []


def test_chapter_revision_keeps_other_chapters_byte_identical():
    m = NovelRevisionManager()
    base = _outline()
    m._call_revision_llm = lambda prompt, num_predict: {
        "chapters": [{"chapter_num": 99, "title": "雪夜", "summary": f"主角是{MARK}。"}]
    }
    res = m.revise_outline(base, "请修改第二章，把雨夜改成雪夜")
    assert res["success"] is True
    out = res["outline"]
    # 目标章：内容已更新，章节号被强制纠正（模型改写 99 不得生效）
    assert out["chapters"][1]["title"] == "雪夜"
    assert out["chapters"][1]["chapter_num"] == 2
    assert MARK in out["chapters"][1]["summary"]
    # 非目标章节：逐字保留（不新增 keywords/characters_involved/key_events 等默认键）
    assert out["chapters"][0] == base["chapters"][0]
    assert out["chapters"][2] == base["chapters"][2]
    assert res["outline"]["revision_meta"]["revision_scope"]["chapter_nums"] == [2]


def test_master_revision_preserves_chapters():
    m = NovelRevisionManager()
    base = _outline()
    m._call_revision_llm = lambda prompt, num_predict: {
        "core_conflict": {"main_conflict": f"主角其实是{MARK}的后代", "antagonist": "测试系统"}
    }
    res = m.revise_outline(base, f"请修改大纲，把大纲第二点改成「主角其实是{MARK}的后代」")
    assert res["success"] is True
    out = res["outline"]
    assert MARK in out["_hierarchical_meta"]["master_outline_ref"]["core_conflict"]["main_conflict"]
    assert out["chapters"] == base["chapters"]
    assert out["revision_meta"]["revision_scope"]["kind"] == "master"


def test_llm_failure_keeps_original_outline():
    m = NovelRevisionManager()
    base = _outline()
    m._call_revision_llm = lambda prompt, num_predict: {}
    res = m.revise_outline(base, "请修改第二章")
    assert res["success"] is False
    assert res["outline"]["chapters"] == base["chapters"]
    assert res["outline"]["pending_revision_requests"]


def test_volume_revision_batches():
    m = NovelRevisionManager()
    base = {"title": "T", "genre": "G", "total_chapters": 10,
            "chapters": [{"chapter_num": i, "title": f"c{i}", "summary": f"s{i}", "volume_num": 1}
                         for i in range(1, 11)]}
    calls = {"n": 0}

    def fake(prompt, num_predict):
        calls["n"] += 1
        import re
        nums = [int(x) for x in re.findall(r'"chapter_num":\s*(\d+)', prompt)]
        return {"chapters": [{"chapter_num": n, "title": f"c{n}-new", "summary": f"s{n}-new"}
                             for n in nums]}

    m._call_revision_llm = fake
    res = m.revise_outline(base, "修改第一卷全部章节")
    assert res["success"] is True
    assert calls["n"] == 2, "10 章应按每批 6 章拆成 2 批"
    assert all(ch["title"].endswith("-new") for ch in res["outline"]["chapters"])
