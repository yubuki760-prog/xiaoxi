"""D15 回归：卷总结镜像需兼容分层大纲。

run4 实拍：volume_summary 实际写在 01_大纲/full_hierarchical_outline.json 的
volume_outlines[]，而 volume_NN_outline.json 是章节数组（无 volume_summary）
→ 只扫 volume_NN_outline.json 时 05_笔记/卷总结_NN.md 永远不生成。
"""
import json

from core.chapter_persistence_subscriber import _refresh_volume_summaries


def test_hierarchical_summary_skips_missing_volume_number(tmp_path):
    from core.chapter_persistence_service import _load_hierarchical_volume_summaries

    outline_dir = tmp_path / "outline"
    outline_dir.mkdir()
    (outline_dir / "full_hierarchical_outline.json").write_text(json.dumps({
        "volume_outlines": [
            {"volume_summary": "缺卷号"},
            {"volume_num": None, "volume_summary": "空卷号"},
            {"volume_num": 2, "volume_summary": "第二卷梗概"},
        ],
    }), encoding="utf-8")

    assert _load_hierarchical_volume_summaries(str(outline_dir)) == {2: "第二卷梗概"}


def test_volume_summary_fallback_to_hierarchical_outline(tmp_path):
    outline_dir = tmp_path / "01_大纲"
    notes_dir = tmp_path / "05_笔记"
    outline_dir.mkdir()
    notes_dir.mkdir()
    (outline_dir / "volume_01_outline.json").write_text(
        json.dumps([{"chapter_num": 1}], ensure_ascii=False), encoding="utf-8"
    )
    (outline_dir / "full_hierarchical_outline.json").write_text(
        json.dumps({"volume_outlines": [{"volume_num": 1, "volume_summary": "第一卷梗概"}]}, ensure_ascii=False),
        encoding="utf-8",
    )

    _refresh_volume_summaries(str(notes_dir), str(outline_dir))

    target = notes_dir / "卷总结_01.md"
    assert target.is_file(), "分层大纲场景下卷总结必须落盘"
    assert "第一卷梗概" in target.read_text(encoding="utf-8")
