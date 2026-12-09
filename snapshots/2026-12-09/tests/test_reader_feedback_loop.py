"""批C 数据反馈闭环测试：JSONL schema 消费 + 趋势聚合 + 大纲软建议（L2 不判罚）。

依据：test_output/交接_网文写作方法论调研_20261203/规范_读者评论采集与记录.md
字段名严格按规范 schema（勿改字段名）；使用边界按软约束精神：
看趋势不追单条、指错类例外优先、建议仅 L2 不判罚、文案三段句式无硬命令词。
"""

import json
import re
import tempfile
from pathlib import Path

from core.reader_feedback_loop import (
    FEEDBACK_FIELD_NAMES,
    HARD_COMMAND_PATTERN,
    apply_suggestions_to_outline,
    build_outline_adjustment_suggestions,
    feedback_signal_from,
    load_feedback_jsonl,
    parse_feedback_line,
    parse_feedback_record,
    summarize_feedback_trends,
)

_HARD_CMD_RE = re.compile(r"必须|每章至少|不少于")


def _rec(**kw):
    """构造一条符合规范 schema 的评论记录。"""
    base = {
        "book": "测试书",
        "platform": "番茄",
        "chapter_no": 12,
        "comment_type": "本章说",
        "content": "这段反转没想到，爽到了",
        "quoted_text": "",
        "reader_alias": "读者A",
        "timestamp": "2026-12-03",
        "sentiment": "正",
        "tags": ["爽点反馈"],
        "status": "未处理",
    }
    base.update(kw)
    return base


class TestSchemaContract:
    def test_field_names_match_spec(self):
        # 勿改字段名：与规范 §2 JSONL schema 逐字段一致
        assert FEEDBACK_FIELD_NAMES == (
            "book", "platform", "chapter_no", "comment_type", "content",
            "quoted_text", "reader_alias", "timestamp", "sentiment", "tags", "status",
        )

    def test_parse_valid_record(self):
        rec = parse_feedback_record(_rec())
        assert rec is not None
        assert rec.content == "这段反转没想到，爽到了"
        assert rec.tags == ["爽点反馈"]
        assert rec.chapter_no == 12

    def test_parse_rejects_missing_content(self):
        data = _rec()
        del data["content"]
        assert parse_feedback_record(data) is None

    def test_parse_rejects_unknown_field_names(self):
        # 字段名拼错（如 chapter）不能被静默吞掉
        data = _rec()
        data["chapter"] = data.pop("chapter_no")
        assert parse_feedback_record(data) is None

    def test_parse_line_skips_broken_json(self):
        assert parse_feedback_line("not a json") is None
        assert parse_feedback_line(json.dumps(_rec(), ensure_ascii=False)) is not None

    def test_load_jsonl_skips_broken_lines(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "2026-12-03_番茄.jsonl"
            lines = [json.dumps(_rec(content=f"c{i}"), ensure_ascii=False) for i in range(3)]
            lines.append("{broken")
            p.write_text("\n".join(lines), encoding="utf-8")
            records = load_feedback_jsonl(p)
        assert len(records) == 3
        assert [r.content for r in records] == ["c0", "c1", "c2"]


class TestTrendRules:
    def test_single_comment_does_not_make_signal(self):
        # 看趋势不追单条：单条弃书点不构成信号
        trend = summarize_feedback_trends([_rec(tags=["弃书点"], sentiment="负")])
        assert trend["signals"] == []
        assert trend["total"] == 1

    def test_consecutive_chapters_make_signal(self):
        records = [
            _rec(chapter_no=10, tags=["弃书点"], sentiment="负"),
            _rec(chapter_no=11, tags=["弃书点"], sentiment="负"),
            _rec(chapter_no=12, tags=["弃书点"], sentiment="负"),
        ]
        trend = summarize_feedback_trends(records)
        sig_tags = [s["tag"] for s in trend["signals"]]
        assert "弃书点" in sig_tags

    def test_same_chapter_repeat_not_signal(self):
        # 同一章刷屏不算趋势（不追单条的另一面：不被单章刷屏带偏）
        records = [_rec(chapter_no=10, tags=["吐槽"], sentiment="负") for _ in range(3)]
        trend = summarize_feedback_trends(records)
        assert trend["signals"] == []

    def test_error_tag_prioritized_even_single(self):
        # 指错类例外优先：单条即入 error_fix_items
        trend = summarize_feedback_trends([
            _rec(chapter_no=12, tags=["指错"], content="第3段人名写错了", sentiment="负"),
        ])
        assert len(trend["error_fix_items"]) == 1
        assert trend["error_fix_items"][0]["content"] == "第3段人名写错了"

    def test_sentiment_distribution(self):
        trend = summarize_feedback_trends([
            _rec(sentiment="正"), _rec(sentiment="正"), _rec(sentiment="负"),
        ])
        assert trend["sentiment_distribution"] == {"正": 2, "中": 0, "负": 1}


class TestOutlineSuggestions:
    def _pacing_report(self):
        return {
            "issues": [
                {
                    "issue_type": "hook_drought",
                    "severity": "high",
                    "chapters": [6, 7, 8, 9, 10],
                    "description": "近5章爽点/钩子断档",
                    "suggestion": "",
                },
                {"issue_type": "minor", "severity": "low", "chapters": [3], "description": "轻微软", "suggestion": ""},
            ],
            "summary": {"overall_health": {"level": "warning"}},
        }

    def test_pacing_report_yields_suggestions(self):
        sug = build_outline_adjustment_suggestions(pacing_report=self._pacing_report(), trend=None)
        assert sug
        assert any("爽点" in s["description"] or "钩子" in s["description"] for s in sug)

    def test_suggestions_are_l2_three_part_no_hard_command(self):
        sug = build_outline_adjustment_suggestions(pacing_report=self._pacing_report(), trend=None)
        for s in sug:
            assert s["level"] == "L2"
            # 三段句式：意图 + 参考带 + 容忍/豁免
            assert s["intent"] and s["reference_band"] and s["tolerance"]
            for text in (s["description"], s["action"], s["tolerance"]):
                assert not _HARD_CMD_RE.search(text), f"硬命令词残留: {text}"
                assert not HARD_COMMAND_PATTERN.search(text), f"硬命令词残留: {text}"

    def test_feedback_trend_yields_suggestions(self):
        records = [
            _rec(chapter_no=10, tags=["弃书点"], sentiment="负", content="节奏太拖"),
            _rec(chapter_no=11, tags=["弃书点"], sentiment="负", content="看不下去了"),
        ]
        trend = summarize_feedback_trends(records)
        sug = build_outline_adjustment_suggestions(pacing_report=None, trend=trend)
        assert sug
        assert all(s["source"] == "reader_feedback" for s in sug)

    def test_suggestions_land_in_future_outline_chapters(self):
        sug = build_outline_adjustment_suggestions(pacing_report=self._pacing_report(), trend=None)
        outline = [
            {"chapter_num": 10, "title": "旧章"},
            {"chapter_num": 11, "title": "后续章"},
            {"chapter_num": 12, "title": "更后章"},
        ]
        updated = apply_suggestions_to_outline(outline, sug, current_chapter=10)
        assert len(updated) == 3
        assert "_feedback_suggestion" not in updated[0]
        assert updated[1]["_feedback_suggestion"]
        assert updated[2]["_feedback_suggestion"]
        # 非破坏：原大纲不动
        assert "_feedback_suggestion" not in outline[1]
        # 章纲原有字段保留
        assert updated[1]["title"] == "后续章"


class TestReaderFeedbackParamWiring:
    def test_feedback_signal_from_variants(self):
        assert feedback_signal_from(None) is None
        sig = feedback_signal_from("单条评论字符串")
        assert sig["total"] == 1
        sig2 = feedback_signal_from([_rec(), _rec(chapter_no=13)])
        assert sig2["total"] == 2

    def test_evaluate_subversion_quality_consumes_feedback(self):
        from core.reader_expectation_engine import ReaderExpectationEngine, SubversionPlan

        engine = ReaderExpectationEngine()
        plan = SubversionPlan(
            plan_id="p1", target_expectation_id="e1", chapter_num=12,
            subversion_description="身份反转", expected_reader_reaction="惊讶",
        )
        records = [
            _rec(chapter_no=12, tags=["爽点反馈"], sentiment="正"),
            _rec(chapter_no=13, tags=["爽点反馈"], sentiment="正"),
        ]
        result = engine.evaluate_subversion_quality(
            plan, "竟然他才是幕后之人。原来如此。", reader_feedback=records,
        )
        assert result["feedback_signal"]["total"] == 2
        # 无反馈时保持兼容
        result2 = engine.evaluate_subversion_quality(plan, "文本", reader_feedback=None)
        assert result2["feedback_signal"] is None
