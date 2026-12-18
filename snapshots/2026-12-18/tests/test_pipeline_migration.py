# tests/test_pipeline_migration.py
"""P4-2 迁移等价测试：角色条目与设定实体校验统一走通用事实管道。"""
import core.chapter_generator as cg_module
import core.fact_pipeline as fp
from core.chapter_generator import ChapterGenerator

CONTENT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断。"


def _cg():
    generator = object.__new__(ChapterGenerator)
    generator.log_callback = lambda *a, **k: None
    generator.project_id = "test_proj"
    return generator


class TestVerifyThroughPipeline:
    def test_character_entries_use_pipeline_kind(self, monkeypatch):
        captured = []

        def fake_verify(claims, text, llm_call=None, window=200):
            captured.extend(claims)
            return {"kept": list(range(len(claims))), "dropped": [], "mode": "llm"}

        monkeypatch.setattr(fp, "verify_claims", fake_verify)
        entries = [{"character": "李默", "type": "成长", "content": "剑断", "evidence": "青锋剑应声崩断", "chapter_start": 5}]
        kept, dropped = _cg()._ghc_verify_candidates(entries, CONTENT)
        assert len(kept) == 1 and dropped == []
        assert captured[0]["kind"] == "character_entry"

    def test_entities_use_pipeline_kind(self, monkeypatch):
        captured = []

        def fake_verify(claims, text, llm_call=None, window=200):
            captured.extend(claims)
            return {"kept": list(range(len(claims))), "dropped": [], "mode": "llm"}

        monkeypatch.setattr(fp, "verify_claims", fake_verify)
        entities = [{"name": "青锋剑", "description": "李默佩剑", "evidence": "青锋剑应声崩断"}]
        out = _cg()._ghc_verify_entities(entities, CONTENT)
        assert len(out) == 1
        assert captured[0]["kind"] == "setting_entity"

    def test_dropped_claim_keeps_shape_for_archive(self, monkeypatch):
        def fake_verify(claims, text, llm_call=None, window=200):
            return {"kept": [], "dropped": [{"claim": claims[0], "reason": "不支持"}], "mode": "llm"}

        monkeypatch.setattr(fp, "verify_claims", fake_verify)
        entries = [{"character": "李默", "type": "成长", "content": "剑断", "evidence": "青锋剑应声崩断", "chapter_start": 5}]
        kept, dropped = _cg()._ghc_verify_candidates(entries, CONTENT)
        assert kept == [] and dropped[0]["reason"] == "不支持"

    def test_switch_off_bypasses_pipeline(self, monkeypatch):
        monkeypatch.setattr(cg_module, "CHARACTER_TIMELINE_VERIFY_ENABLED", False)

        def boom(*args, **kwargs):
            raise AssertionError("不应调用管道")

        monkeypatch.setattr(fp, "verify_claims", boom)
        entries = [{"character": "李默", "content": "x"}]
        kept, dropped = _cg()._ghc_verify_candidates(entries, CONTENT)
        assert kept == entries and dropped == []
