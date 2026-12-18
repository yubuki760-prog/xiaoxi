"""GI-20261217-012047-27720d 分卷嵌套章纲扁平化回归（六类）。

自 tests/test_outline_boundary_review.py 拆出（体积红线），聚焦
core/outline_chapter_rows.iter_chapter_rows 的展开/排序/去重契约与
跨卷未来章边界拦截。
"""
from core.outline_boundary_review import adjudicate_outline_boundary, future_outline_rows
from core.outline_chapter_rows import iter_chapter_rows


def _volumes_outline():
    return {
        "volumes": [
            {"volume_num": 1, "chapters": [
                {"chapter_num": 1, "summary": "开局"},
                {"chapter_num": 2, "summary": "第2章"},
            ]},
            {"volume_num": 2, "chapters": [
                {"chapter_num": 3, "summary": "取得密信",
                 "key_scenes": ["林远在密室中打开保险柜取出密信并拍照"]},
            ]},
        ]
    }


def test_volumes_only_rows_flatten_and_future_rows_cross_volume():
    rows = iter_chapter_rows(_volumes_outline())
    assert [r["chapter_num"] for r in rows] == [1, 2, 3]
    assert rows[2]["volume_num"] == 2
    assert [r["chapter_num"] for r in future_outline_rows(_volumes_outline(), 2)] == [3]


def test_original_outline_volumes_normalise_into_chapters():
    from core.quality_context_assembler import _normalise_chapters

    base = {"original_outline": _volumes_outline()}
    _normalise_chapters(base)
    assert [r["chapter_num"] for r in base["chapters"]] == [1, 2, 3]


def test_cross_volume_future_scene_echo_is_blocked():
    result = adjudicate_outline_boundary(
        {"premature_events": []},
        "本章里，林远在密室中打开保险柜取出密信并拍照后离开。",
        2, _volumes_outline(),
    )
    assert result["passed"] is False
    assert result["evaluation_status"] == "completed"
    assert result["outline_boundary_findings"][0]["future_chapter"] == 3


def test_volume_only_estimated_chapters_is_explicit_outline_unavailable():
    from core.outline_boundary_review import check_outline_boundary_ai

    class _Host:
        def _call_model(self, *args, **kwargs):
            raise AssertionError("无真实章纲不得调用模型")

    outline = {"volumes": [{"volume_num": 1, "estimated_chapters": 20}]}
    result = check_outline_boundary_ai(_Host(), "正文", 2, outline)
    assert result["evaluation_status"] == "outline_unavailable"
    assert result["not_evaluated"] is True

    from core.quality_inspection_runtime import build_ai_tasks

    class _Inspector:
        def _build_ai_check_tasks(self, *_args):
            return {}

    tasks = build_ai_tasks(_Inspector(), "正文", 2, None, outline, "", 2, {}, {})
    assert "outline_boundary" in tasks  # 检查项不得凭空消失


def test_missing_chapter_num_kept_last_and_never_future():
    outline = {"chapters": [{"chapter_num": 3, "summary": "c"}, {"summary": "无章号"}]}
    rows = iter_chapter_rows(outline)
    assert [r.get("chapter_num") for r in rows] == [3, None]
    assert [r.get("chapter_num") for r in future_outline_rows(outline, 2)] == [3]
    assert future_outline_rows({"chapters": [{"summary": "无章号"}]}, 1) == []


def test_duplicate_chapter_num_deduped_first_seen():
    outline = {"chapters": [
        {"chapter_num": 2, "summary": "b"},
        {"chapter_num": 2, "summary": "b-dup"},
        {"chapter_num": 3, "summary": "c"},
    ]}
    rows = iter_chapter_rows(outline)
    assert [r["chapter_num"] for r in rows] == [2, 3]
    assert rows[0]["summary"] == "b"
