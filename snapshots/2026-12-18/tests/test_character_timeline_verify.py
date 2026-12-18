# tests/test_character_timeline_verify.py
"""P2-5a 条目 LLM 二次语义校验契约测试。

覆盖：keep/drop 判定、非法输出/异常 fail-open、无候选零调用、证据窗口、
开关关闭、驳回条目留档、证据空白容错、单条 dict 兼容、内容长度上限。
"""
import core.chapter_generator as cg_module
import core.llm_utils as llm_utils
from core import character_timeline_entries as t
from core.chapter_generator import ChapterGenerator

CHAPTER_TEXT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断，他只握着半截断剑。"


def _call(reply, calls=None):
    def fake_call(**kwargs):
        if calls is not None:
            calls.append(kwargs)
        return {"success": True, "content": reply}
    return fake_call


class FakeRepo:
    def __init__(self, cards):
        self.cards = cards
        self.updated = {}

    def list_cards(self):
        return self.cards

    def update_assets(self, card_id, assets):
        self.updated[card_id] = assets
        for card in self.cards:
            if card.get("card_id") == card_id:
                card["character_assets"] = assets
        return True


def _cg():
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


def _card(assets=None):
    return {"name": "李默", "card_id": "card_limo", "character_assets": assets or {"stages": []}}


def _entry(content="青锋剑崩断，李默只余断剑", chapter=5):
    return {
        "type": "成长",
        "content": content,
        "character": "李默",
        "chapter_start": chapter,
        "evidence": "青锋剑应声崩断",
    }


class TestVerifyEntries:
    def test_keep_all(self):
        entries = [_entry()]
        result = t.verify_entries(entries, CHAPTER_TEXT, _call([{"index": 0, "verdict": "keep"}]))
        assert result["mode"] == "llm"
        assert result["kept"] == [0] and result["dropped"] == []

    def test_drop_one_with_reason(self):
        entries = [_entry(), _entry("李默悟出绝世剑法", 6)]
        reply = [{"index": 0, "verdict": "keep"}, {"index": 1, "verdict": "drop", "reason": "正文无此悟道情节"}]
        result = t.verify_entries(entries, CHAPTER_TEXT, _call(reply))
        assert result["kept"] == [0]
        assert len(result["dropped"]) == 1
        assert result["dropped"][0]["index"] == 1
        assert "无此悟道" in result["dropped"][0]["reason"]

    def test_invalid_output_fail_open(self):
        result = t.verify_entries([_entry()], CHAPTER_TEXT, _call("不是JSON"))
        assert result["mode"] == "fallback"
        assert result["kept"] == [0] and result["dropped"] == []

    def test_llm_exception_fail_open(self):
        def boom(**kwargs):
            raise RuntimeError("llm down")
        result = t.verify_entries([_entry()], CHAPTER_TEXT, boom)
        assert result["mode"] == "fallback" and result["kept"] == [0]

    def test_no_candidates_skips_call(self):
        calls = []
        result = t.verify_entries([], CHAPTER_TEXT, _call([], calls))
        assert result["mode"] == "skip" and calls == []

    def test_prompt_contains_evidence_window(self):
        calls = []
        t.verify_entries([_entry()], CHAPTER_TEXT, _call([{"index": 0, "verdict": "keep"}], calls))
        prompt = calls[0]["user_prompt"]
        assert "青锋剑应声崩断" in prompt
        assert "魔将" in prompt  # 证据窗口带入上下文
        assert calls[0]["enforce_json"] is True


class TestWiring:
    def test_drop_filters_and_records(self, monkeypatch):
        monkeypatch.setattr(
            llm_utils, "llm_call",
            _call([{"index": 0, "verdict": "drop", "reason": "证据不支持"}]),
        )
        repo = FakeRepo([_card()])
        raw = [{"character": "李默", "type": "成长", "content": "李默悟出绝世剑法", "evidence": "青锋剑应声崩断"}]
        stats = _cg()._ghc_feedback_character_entries(raw, CHAPTER_TEXT, 5, repo)
        assert stats["added"] == []
        assert len(stats["rejected"]) == 1

    def test_dropped_entry_persisted_with_reason(self, monkeypatch):
        monkeypatch.setattr(
            llm_utils, "llm_call",
            _call([{"index": 0, "verdict": "drop", "reason": "归属错误"}]),
        )
        repo = FakeRepo([_card()])
        raw = [{"character": "李默", "type": "成长", "content": "李默悟出绝世剑法", "evidence": "青锋剑应声崩断"}]
        _cg()._ghc_feedback_character_entries(raw, CHAPTER_TEXT, 5, repo)
        rejected = repo.updated["card_limo"]["rejected_entries"]
        assert rejected and rejected[-1]["reject_reason"] == "归属错误"

    def test_switch_off_skips_llm(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)
        calls = []
        monkeypatch.setattr(llm_utils, "llm_call", _call([{"index": 0, "verdict": "drop"}], calls))
        repo = FakeRepo([_card()])
        raw = [{"character": "李默", "type": "成长", "content": "青锋剑崩断", "evidence": "青锋剑应声崩断"}]
        stats = _cg()._ghc_feedback_character_entries(raw, CHAPTER_TEXT, 5, repo)
        assert calls == [] and len(stats["added"]) == 1


class TestOmissions:
    def test_evidence_whitespace_tolerant(self):
        text = "李默握紧青锋剑。\n青锋剑应声崩断。"
        raw = {"character": "李默", "content": "剑断", "evidence": "青锋剑 应声崩断"}
        entry, _events = t.entry_from_raw(raw, text, 5)
        assert entry is not None

    def test_single_dict_entry_accepted(self):
        entries = t.normalize_entries({"content": "单条", "chapter_start": 3})
        assert len(entries) == 1 and entries[0]["content"] == "单条"

    def test_content_length_capped(self):
        entry = t.normalize_entry({"content": "字" * 500, "chapter_start": 1, "detail": "详" * 1000})
        assert len(entry["content"]) <= 200
        assert len(entry["detail"]) <= 800
