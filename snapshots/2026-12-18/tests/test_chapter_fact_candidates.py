"""中文事实候选的确定性契约：只提示复核，不断言硬事实。"""
from core.chapter_fact_candidates import (
    detect_knowledge_candidates,
    detect_power_cost_candidates,
)


def assert_located(finding, content, chapter):
    start, end = finding["char_start"], finding["char_end"]
    assert finding["chapter"] == chapter
    assert finding["quote"] == content[start:end]
    assert 0 <= start < end <= len(content)
    assert len(finding["quote"]) <= 120
    assert finding["severity"] == "review"
    assert finding["source"] == "deterministic_candidate"
    assert finding["needs_review"] is True
    assert finding["auto_rewrite"] is False
    assert finding["issue"] and finding["suggestion"]


def test_previous_chapter_recording_acquisition_legal():
    chapters = [
        {"chapter_num": 1, "content": "他们在档案室找到录音。"},
        {"chapter_num": 2, "content": "她已经确认录音里的对话内容。"},
    ]
    assert detect_knowledge_candidates(chapters) == []


def test_unacquired_log_confirmation_is_candidate():
    content = "她已经确认日志里记录了交易名单。"
    result = detect_knowledge_candidates([{"chapter_num": 8, "content": content}])
    assert len(result) == 1
    finding = result[0]
    assert_located(finding, content, 8)
    assert finding["type"] == "knowledge_without_acquisition"
    assert finding["evidence_term"] == "日志"
    assert "确认" in finding["quote"] and "日志" in finding["quote"]


def test_same_chapter_chip_found_before_confirmation_legal():
    content = "他先在铁盒里找到芯片，随后确认芯片里的全部内容。"
    assert detect_knowledge_candidates([{"chapter_num": 3, "content": content}]) == []


def test_confirmation_before_same_chapter_acquisition_still_review():
    content = "她已经确认日志内容，之后才在抽屉里找到日志。"
    result = detect_knowledge_candidates([{"chapter_num": 4, "content": content}])
    assert len(result) == 1
    assert_located(result[0], content, 4)


def test_before_acquisition_temporal_clause_is_not_evidence():
    content = "在找到日志之前，她早已确认日志里的名单。"
    result = detect_knowledge_candidates([{"chapter_num": 4, "content": content}])
    assert result and all(item["evidence_term"] == "日志" for item in result)


def test_speculation_and_explicit_unknown_are_exempt():
    chapters = [
        {"chapter_num": 1, "content": "她推测日志可能记录了另一条路线。"},
        {"chapter_num": 2, "content": "她不知道日志里写了什么，也无法确认日志的真伪。"},
        {"chapter_num": 3, "content": "没有证据表明有人已经证实日志内容。"},
        {"chapter_num": 4, "content": "她猜测信件也许提到了那笔钱。"},
    ]
    assert detect_knowledge_candidates(chapters) == []


def test_dialogue_asking_and_explaining_source_is_not_missing_acquisition():
    content = (
        "林越拆开信封，里面是几页平台访问日志。\n"
        "“老师，这日志哪来的？”\n"
        "“平台管理员是我同学。”孟广白说。"
    )
    assert detect_knowledge_candidates([{"chapter_num": 3, "content": content}]) == []


def test_taking_photo_or_preparing_testimony_is_not_missing_acquisition():
    chapters = [
        {"chapter_num": 15, "content": "林越拍了张白板的照片发过去，随后确认照片里的三条曲线。"},
        {"chapter_num": 18, "content": "吴师兄说：“你得找发帖人出书面证词。”林越早就知道这个结果。"},
    ]
    assert detect_knowledge_candidates(chapters) == []


def test_deep_empathy_with_nosebleed_has_cost():
    content = "她深度共情，试图感知对方残留的情绪，随后流出鼻血。"
    assert detect_power_cost_candidates(6, content) == []


def test_forced_memory_read_without_cost_is_candidate():
    content = "她强行读取记忆，想找出那段被隐藏的画面。"
    result = detect_power_cost_candidates(6, content)
    assert len(result) == 1
    finding = result[0]
    assert_located(finding, content, 6)
    assert finding["type"] == "power_use_without_cost"
    assert finding["evidence_term"] == "强行读取"
    assert "强行读取" in finding["quote"]


def test_mention_of_empathy_alone_is_not_power_use():
    assert detect_power_cost_candidates(2, "她的共情能力一直很稳定。") == []
    assert detect_power_cost_candidates(2, "她以基础触觉共情安抚来人。") == []


def test_power_detection_uses_whole_chapter_costs_and_custom_terms():
    assert detect_power_cost_candidates(2, "她强行读取记忆。后来她头痛欲裂。") == []
    content = "她强行搜魂，寻找线索。"
    result = detect_power_cost_candidates(9, content, ability_terms=["强行搜魂"])
    assert len(result) == 1
    assert_located(result[0], content, 9)
    assert detect_power_cost_candidates(
        9, "她强行搜魂，随后开始干呕。", ability_terms=["强行搜魂"],
    ) == []


def test_negated_cost_and_machine_overload_do_not_suppress_or_trigger():
    result = detect_power_cost_candidates(2, "她强行读取记忆，没有任何代价，也没有头痛。")
    assert len(result) == 1
    assert_located(result[0], "她强行读取记忆，没有任何代价，也没有头痛。", 2)
    assert detect_power_cost_candidates(2, "服务器过载，日志中断。") == []
    assert len(detect_power_cost_candidates(2, "她过载了。")) == 1


def test_plain_recollection_is_not_knowledge_without_acquisition():
    content = "她回忆日志里的内容，清楚每一行记录。"
    assert detect_knowledge_candidates([{"chapter_num": 2, "content": content}]) == []


def test_chapter_number_body_and_custom_evidence_terms():
    content = "她已确认密信的内容。"
    result = detect_knowledge_candidates(
        [{"number": 11, "body": content}], evidence_terms=["密信"],
    )
    assert len(result) == 1
    assert_located(result[0], content, 11)
    assert result[0]["evidence_term"] == "密信"


def test_knowledge_candidates_sorted_deduplicated_and_capped_at_eight():
    sentences = [f"第{i}次，她确认日志内容，并有独特细节{i}。" for i in range(10)]
    content = "".join(sentences)
    result = detect_knowledge_candidates([
        {"chapter_num": 5, "content": content + sentences[0]},
    ])
    assert len(result) == 8
    assert [item["char_start"] for item in result] == sorted(
        item["char_start"] for item in result
    )
    assert len({(item["char_start"], item["char_end"], item["evidence_term"]) for item in result}) == 8
