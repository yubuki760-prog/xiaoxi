"""Accepted previous-chapter replay and short-sequence regression tests moved unchanged"""

from __future__ import annotations




def test_generation_rejects_near_verbatim_replay_of_accepted_previous_chapter(tmp_path):
    import hashlib
    import json

    from core.plot_arc_generator import PlotArcGenerator

    previous = (
        "沈砚秋强迫自己移开视线，手指颤抖着想要关掉加热灯。"
        "培养皿内的液体突然爆发刺眼蓝光，直接冲击她的视网膜。"
        "她看见受害者临终前的画面，听见骨骼碎裂的声音，却无法区分现实和幻觉。"
        "那些画面像碎片一样挤进脑海，她扶住桌沿，反复提醒自己必须记住编号和时间。"
        "门外的脚步声越来越近，她却仍无法把视线从婚戒上移开。"
    )
    directory = tmp_path / "02_章节" / "第002章"
    (directory / "system").mkdir(parents=True)
    digest = hashlib.sha256(previous.encode("utf-8")).hexdigest()
    (directory / "正文.md").write_text(previous, encoding="utf-8")
    (directory / "chapter_002.json").write_text(json.dumps({"content_hash": digest}), encoding="utf-8")
    (directory / "system" / "state.json").write_text(json.dumps({
        "accepted_hash": digest, "source_status": "accepted_ai",
    }), encoding="utf-8")
    replay = previous.replace("沈砚秋", "她", 1)
    gen = PlotArcGenerator.__new__(PlotArcGenerator)
    gen._generation_task_plan = {
        "project_dir": str(tmp_path), "chapter_num": 3, "start_chapter": 3,
    }
    assert gen._is_content_duplicate("本章已有一段新行动。", replay) is True


def test_short_paragraph_sequence_replay_is_rejected_without_blocking_one_bridge():
    from core.arc_beat_repetition_guard import cross_segment_repetition_findings

    previous = (
        "门被猛地撞开了。\n\n"
        "手电筒的光柱瞬间刺破昏暗，直接打在培养皿上，激起耀眼蓝光，照亮她苍白的脸。\n\n"
        "她低声咒骂，试图用旧报纸捂住培养皿，但血淋淋的画面仍透过纸张钻出来。\n\n"
        "她心脏狂跳，必须立刻选择是继续查明真相还是趁现在销毁证据。"
        "门外的人开始倒计时，她的手指停在开关和试管之间，任何选择都会留下无法撤回的后果。"
    )
    replay = previous.replace("沈砚秋", "她")
    findings = cross_segment_repetition_findings(previous, replay)
    assert any(item.get("type") == "cross_chapter_shared_sequence" for item in findings)

    bridge = "门被猛地撞开，强光落在培养皿上。她抬起头，第一次看清带队者的编号。"
    assert cross_segment_repetition_findings(previous, bridge) == []
