"""TR-5.3：短章扩写不得用轻微改写的大段复读凑字数。"""
from __future__ import annotations

from core.chapter_text_risk_signals import analyze_text_risks

FIRST = (
    "林越把三份心率曲线投到幕布上，红线在第三轮换气节点同时抬起。"
    "他逐项解释版本更新与共振窗口，要求公司代表说明事故前的修改记录。"
    "会议室里没有人说话，只有激光笔落在屏幕上的轻响。"
    "林越没有放慢语速，他把停赛通知和事故记录并排放在桌上，要求对方当场解释数据为何被修改。"
)
NEAR_COPY = (
    "林越把三份心率曲线投到幕布上，红线在第三轮换气节点同时抬起。"
    "他逐条解释版本变化与共振区间，要求公司代表说明事故之前的修改日志。"
    "会议室里没人开口，只剩激光笔落在幕布上的轻响。"
    "林越没有放慢语速，他把停赛通知和事故记录并排放在桌上，要求对方当场解释数据为何被改动。"
)
DISTINCT = (
    "周启明在侧翼卡住对手的收势，裁判随即宣布得分。"
    "林越扶住场边栏杆，右臂的麻木还没有退去，却把下一轮的切换顺序划掉。"
    "这一次他们不再照搬官方推荐，而是把主攻机会留给队友。"
    "记分牌翻过一页，周启明回头看了他一眼，两人都没有提刚才那次险些失控的换气。"
)


def test_within_chapter_near_duplicate_paragraph_is_hard_finding():
    report = analyze_text_risks(
        FIRST + "\n\n" + NEAR_COPY,
        chapter=19, previous_chapters={},
    )
    findings = [item for item in report["hard_findings"]
                if item["type"] == "within_chapter_approximate_repetition"]
    assert findings, report["hard_findings"]
    finding = findings[0]
    assert finding["requires_revision"] is True
    assert finding["paragraph_index"] == 2
    assert finding["first_paragraph_index"] == 1
    assert finding["score"] >= 0.82
    assert "新场景" in finding["suggestion"]
    assert finding["evidence"] and finding["previous_evidence"]


def test_distinct_scene_paragraphs_are_not_flagged():
    report = analyze_text_risks(
        FIRST + "\n\n" + DISTINCT,
        chapter=19, previous_chapters={},
    )
    assert report["hard_findings"] == []


def test_exact_duplicate_is_left_to_exact_paragraph_audit_without_double_count():
    content = FIRST + "\n\n" + FIRST
    report = analyze_text_risks(content, chapter=19, previous_chapters={})
    assert not [item for item in report["hard_findings"]
                if item["type"] == "within_chapter_approximate_repetition"]

    from core.chapter_text_audit import audit_chapter_text

    exact = audit_chapter_text(content, chapter=19)
    assert any(item["type"] == "within_chapter_duplicate_paragraph"
               for item in exact["hard_findings"])
