"""近似段落重复与章末推进：只报高置信重复，空泛章末仅建议复核。"""
from __future__ import annotations

from core import chapter_text_audit
from core.chapter_text_risk_signals import analyze_text_risks, apply_text_risk_signals

SOURCE = (
    "雨水沿着破旧的窗框流进工作台，沈砚秋没有抬头。她把拆开的录音机重新装好，"
    "指尖却停在磁带边缘。刚才那阵脚步声已经消失，楼道里只剩下水滴落下的声音。"
    "过了很久，她才从抽屉里取出一张泛黄的地图，用铅笔圈出城北的旧仓库。"
)
REWRITTEN = (
    "雨水顺着破旧的窗框流进工作台，沈砚秋仍没有抬头。她把拆开的录音机重新装好，"
    "指尖却停在磁带边缘。刚才那阵脚步声已经消散，楼道里只剩下水滴落地的声音。"
    "过了许久，她才从抽屉里取出一张泛黄的地图，用铅笔标出城北的旧仓库。"
)
VAGUE_ENDING = (
    "黎明还没有到来，他仍在等待。命运的齿轮在暗处缓缓转动，等待着他的是未知的风暴。"
    "故事才刚刚开始，一切才刚刚开始，没有人知道最终的答案。"
)


def test_repeated_long_dialogue_question_is_hard_but_short_command_is_not():
    question = (
        "如果你们真的相信这是违禁品，为什么它会在接触特定材质时产生如此剧烈的排斥反应？"
        "告诉我，你们真的确定能控制这种活性物质吗？"
    )
    paragraphs = [f"“{question}”她提高声音问道。", "“你是在威胁我们？”调查员冷笑。",
                  "她没有退让，要求查看封存记录。"]
    paragraphs += [f"“{question}”她再次喊道。" for _ in range(3)]
    report = analyze_text_risks("\n\n".join(paragraphs), chapter=3)
    loops = [item for item in report["hard_findings"]
             if item.get("type") == "within_chapter_dialogue_loop"]
    assert len(loops) == 1
    assert loops[0]["occurrences"] >= 4
    assert "新信息" in loops[0]["suggestion"]
    from core.arc_beat_repetition_guard import has_self_repetition

    assert has_self_repetition("\n\n".join(paragraphs)) is True

    short = "\n\n".join("“闭嘴。”他说。" for _ in range(4))
    assert not [item for item in analyze_text_risks(short, chapter=3)["hard_findings"]
                if item.get("type") == "within_chapter_dialogue_loop"]


def test_close_rewrite_of_long_previous_paragraph_is_located_with_two_evidence_excerpts():
    report = analyze_text_risks(
        REWRITTEN, chapter=2, previous_chapters={1: [SOURCE]},
    )
    assert report["status"] == "executed"
    assert len(report["hard_findings"]) == 1
    finding = report["hard_findings"][0]
    assert finding["type"] == "approximate_repetition"
    assert finding["requires_revision"] is True
    assert finding["source_chapter"] == 1
    assert finding["score"] >= 0.82
    assert finding["algorithm"] == "sequence_matcher_ratio_or_char_8gram_jaccard"
    assert finding["ngram_size"] == 8
    assert finding["similarity_threshold"] == 0.82
    assert finding["min_paragraph_chars"] == 100
    assert 0 < len(finding["evidence"]) <= 240
    assert 0 < len(finding["previous_evidence"]) <= 240
    assert "旧仓库" in finding["previous_evidence"]


def test_short_callback_same_sentence_and_intentional_refrain_are_not_hard():
    callback = "他又想起那句“别回头”。"
    refrain = "“别回头，别回头。”他在风雨里反复念着这句话，声音很快被雷声吞没。"
    previous = {1: [callback, "别回头。"]}
    report = analyze_text_risks(
        callback + "\n\n" + refrain + "\n\n她转身把门上的铜锁扣紧。",
        chapter=2, previous_chapters=previous,
    )
    assert report["hard_findings"] == []


def test_reasonable_foreshadowing_is_not_reported_as_repetition():
    previous = {1: [SOURCE]}
    content = (
        "她始终记得地图上那个被铅笔圈出的仓库，却没有立刻说破。雨停以后，"
        "她把旧钥匙和铁盒塞进背包，又检查了一遍门上的铜锁。明天她要先确认仓库后门的编号，"
        "再去追查是谁划掉了地图上的另一条路；这一次，她不打算听从任何人的劝阻。"
    )
    from core.chapter_text_audit import non_whitespace_count
    assert non_whitespace_count(content) >= 100
    report = analyze_text_risks(content, chapter=3, previous_chapters=previous)
    assert report["paragraphs_checked"] == 1
    assert report["hard_findings"] == []


def test_repeated_choice_and_door_handle_beat_is_hard_even_for_short_paragraphs():
    first = (
        "门把手被猛地转动，发出刺耳的金属摩擦声。她知道自己必须立刻做出选择："
        "是继续坚持查明真相，还是趁现在销毁证据？"
    )
    second = (
        "门把手再次被转动，发出刺耳的金属摩擦声。她知道自己必须立刻做出选择："
        "是继续坚持查明真相，还是趁现在销毁证据？"
    )
    report = analyze_text_risks(
        first + "\n\n" + "她把强酸倒进废液槽，门外的撞击声没有停止。" + "\n\n" + second,
        chapter=3, previous_chapters={},
    )
    findings = [
        item for item in report["hard_findings"]
        if item.get("type") == "within_chapter_repeated_action_beat"
    ]
    assert len(findings) == 1
    assert findings[0]["requires_revision"] is True
    assert findings[0]["evidence"]
    assert findings[0]["previous_evidence"]


def test_single_choice_and_door_handle_is_not_repeated_action_beat():
    text = (
        "门把手被猛地转动，发出刺耳的金属摩擦声。她知道自己必须立刻做出选择："
        "是继续坚持查明真相，还是趁现在销毁证据？"
    )
    report = analyze_text_risks(text, chapter=3, previous_chapters={})
    assert not [
        item for item in report["hard_findings"]
        if item.get("type") == "within_chapter_repeated_action_beat"
    ]


def test_long_intentional_refrain_with_new_surrounding_event_is_not_hard():
    old = (
        "别回头，别回头。母亲的声音留在狭窄的楼道里，她攥着车票一路奔向渡口，"
        "不敢看身后摇晃的灯。船离岸时，她才把那封没有寄出的信塞进衣袋。"
        "那天晚上，她在船舱里把母亲留下的地址看了一遍又一遍，直到纸上的字迹被汗水浸得模糊。"
    )
    new = (
        "别回头，别回头。她在心里重复着这句话，脚下却没有停。冷库的门在身后缓缓合拢，"
        "她抱着刚找到的药箱穿过走廊，把追兵的脚步声隔在厚重的铁门另一侧。"
        "直到确认身后没有第二个人跟进来，她才扶着冰冷的墙壁停下来喘气。"
    )
    from core.chapter_text_audit import non_whitespace_count
    assert non_whitespace_count(old) >= 100 and non_whitespace_count(new) >= 100
    report = analyze_text_risks(new, chapter=3, previous_chapters={1: [old]})
    assert report["paragraphs_checked"] == 1
    assert report["hard_findings"] == []


def test_meta_words_with_real_decision_discovery_or_suspense_do_not_trigger_advisory():
    endings = [
        "他不知道的是，命运的齿轮已经转动；但此刻他捏紧那封血书，决定连夜赶往城北仓库。",
        "故事才刚刚开始——门外突然响起三下敲门声，门缝下随即渗进一道血迹。",
        "一切才刚刚开始。她翻开泛黄的档案，发现失踪者名单上多出了自己的名字。",
        "“别回头，他就在你身后。”他听见这句话，立刻握住了腰间的刀柄。",
        "他不知道的是，门外忽然传来一阵脚步声，紧接着，门把手缓缓转动。",
        "故事才刚刚开始。“那个人并不是我的父亲。”她终于说出了藏了多年的秘密。",
    ]
    for ending in endings:
        report = analyze_text_risks(ending, chapter=4, previous_chapters={})
        assert report["advisory_findings"] == [], ending


def test_vague_waiting_without_new_progress_returns_non_blocking_advisory():
    report = analyze_text_risks(VAGUE_ENDING, chapter=4, previous_chapters={})
    assert report["hard_findings"] == []
    assert len(report["advisory_findings"]) == 1
    finding = report["advisory_findings"][0]
    assert finding["type"] == "ending_progress_review"
    assert finding["requires_revision"] is False
    assert finding["evidence"]
    assert finding["reason"]
    assert finding["window_non_whitespace_chars"] <= 350
    vague_storm = "命运的齿轮缓缓转动，未知的风暴即将出现，而他只能继续等待。"
    assert len(analyze_text_risks(
        vague_storm, chapter=4, previous_chapters={},
    )["advisory_findings"]) == 1
    early_marker = "故事才刚刚开始。" + "他站在空荡的站台上等待。" * 20
    early_report = analyze_text_risks(early_marker, chapter=4, previous_chapters={})
    early_finding = early_report["advisory_findings"][0]
    assert early_finding["meta_markers"] == ["故事才刚刚开始", "才刚刚开始"]
    assert "故事才刚刚开始" in early_finding["evidence"]


def test_decision_to_keep_waiting_is_not_new_progress():
    content = "黎明仍未到来，他决定继续等待。命运的齿轮没有给他答案，故事才刚刚开始。"
    report = analyze_text_risks(content, chapter=4, previous_chapters={})
    assert len(report["advisory_findings"]) == 1


def test_apply_hard_finding_feeds_both_issue_lists_and_fails_inspection():
    inspection = {"issues": ["原问题"], "mechanical_issues": [], "passed": True}
    report = apply_text_risk_signals(
        inspection, REWRITTEN, chapter=2, previous_chapters={1: [SOURCE]},
    )
    issue = report["hard_findings"][0]["issue"]
    assert inspection["text_risk_audit"] is report
    assert issue in inspection["issues"]
    assert issue in inspection["mechanical_issues"]
    assert inspection["passed"] is False
    apply_text_risk_signals(
        inspection, REWRITTEN, chapter=2, previous_chapters={1: [SOURCE]},
    )
    assert inspection["issues"].count(issue) == 1
    assert inspection["mechanical_issues"].count(issue) == 1


def test_apply_advisory_only_does_not_change_passed_or_hard_issue_lists():
    inspection = {"issues": [], "mechanical_issues": [], "advisory_findings": [], "passed": True}
    report = apply_text_risk_signals(
        inspection, VAGUE_ENDING, chapter=4, previous_chapters={},
    )
    assert report["advisory_findings"]
    assert inspection["advisory_findings"][0]["type"] == "ending_progress_review"
    assert inspection["passed"] is True
    assert inspection["issues"] == []
    assert inspection["mechanical_issues"] == []


def test_missing_previous_source_is_explicit_uncovered_not_false_success():
    report = analyze_text_risks(REWRITTEN, chapter=2)
    assert report["status"] == "uncovered"
    assert report["checked"] is False
    assert report["previous_coverage"] == "unavailable"
    assert report["approximate_repetition_checked"] is False
    assert report["hard_findings"] == []


def test_unreadable_previous_source_is_explicit_and_not_reported_as_checked(
    tmp_path, monkeypatch,
):
    def fail_read(*_args, **_kwargs):
        raise PermissionError("previous body unreadable")

    monkeypatch.setattr(chapter_text_audit, "load_previous_paragraphs", fail_read)
    report = analyze_text_risks(
        REWRITTEN, chapter=2, project_dir=str(tmp_path),
    )
    assert report["status"] == "partial"
    assert report["previous_coverage"] == "incomplete"
    assert "previous body unreadable" in report["previous_source_error"]
    assert report["previous_chapters_checked"] == []


def test_paragraph_below_100_non_whitespace_chars_is_never_hard():
    from core.chapter_text_audit import non_whitespace_count

    short = ("她把地图摊在桌上，听见门外脚步声后没有抬头。" * 6)[:99]
    assert non_whitespace_count(short) == 99
    report = analyze_text_risks(short, chapter=2, previous_chapters={1: [short]})
    assert report["hard_findings"] == []


def test_run013_repeated_air_clause_between_short_paragraphs_is_hard_with_exact_evidence():
    first = (
        "她迅速切断人偶的外部连接，将那个存储着监控录像的核心芯片拔下来，塞进电磁屏蔽箱里。"
        "与此同时，工作室里的空气仿佛凝固了，连窗外滂沱大雨敲击铁皮屋顶的声响都似乎远去了一瞬。"
    )
    second = (
        "工作室里的空气仿佛凝固了，连窗外滂沱大雨敲击铁皮屋顶的声响都似乎远去了一瞬。"
        "只有那瓶静默显影液在桌面上微微颤动，像是在等待某种未知的审判。"
    )
    report = analyze_text_risks(first + "\n\n" + second, chapter=1, previous_chapters={})

    findings = [item for item in report["hard_findings"] if item["type"] == "within_chapter_shared_clause"]
    assert len(findings) == 1
    finding = findings[0]
    assert "空气仿佛凝固" in finding["evidence"]
    assert finding["first_paragraph_index"] == 1
    assert finding["paragraph_index"] == 2
    assert finding["shared_chars"] >= 28


def test_run013_repeated_gray_image_without_long_clause_is_advisory_not_hard():
    first = (
        "她站起身，走到工作台旁，拿起一把精密的镊子。人偶的右臂关节呈现出一种诡异的灰败色，"
        "那是严重的金属腐蚀。更奇怪的是，那些腐蚀的边缘并非随机分布，而是呈现出某种规律的几何状裂痕，"
        "仿佛是被某种高强度的酸液或是高频能量瞬间蚀刻出来的。"
    )
    second = (
        "沈砚秋没理他，而是将镊子探入人偶的关节缝隙。那里原本应该光滑的金属表面，"
        "此刻却呈现出一种诡异的灰败色。她小心翼翼地夹起一块微小的逻辑板碎片，"
        "将其放入显微镜下观察。"
    )
    report = analyze_text_risks(first + "\n\n" + second, chapter=1, previous_chapters={})

    assert not [item for item in report["hard_findings"] if "灰败" in str(item)]
    advisories = [item for item in report["advisory_findings"] if item["type"] == "recurring_image_review"]
    assert len(advisories) == 1
    assert "灰败色" in advisories[0]["evidence"]
    assert advisories[0]["requires_revision"] is False
