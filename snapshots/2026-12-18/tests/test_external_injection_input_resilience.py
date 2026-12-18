"""P342: external knowledge injection must tolerate missing genre and counters."""

from __future__ import annotations

from core.context_external_injection_mixin import ContextExternalInjectionMixin


class _Injector(ContextExternalInjectionMixin):
    def __init__(self, count=0, text="rules"):
        self.count = count
        self.text = text
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append(msg)

    def _par_from_permanent_db(self, genre, text, count):
        return self.text, self.count

    def _par_from_knowledge_manager(self, text, count):
        return text, count


def test_cross_work_fusion_none_or_non_string_genre_uses_general_template():
    injector = _Injector()

    assert "通用融合模板" in injector._inject_cross_work_fusion(None)
    assert "通用融合模板" in injector._inject_cross_work_fusion(7)
    assert "仙侠题材融合模板" in injector._inject_cross_work_fusion("仙侠")


def test_poison_rules_bad_count_does_not_crash_or_log_success():
    injector = _Injector(count="bad")

    assert injector._inject_poison_avoidance_rules(None) == "rules"
    assert not any("共注入" in line for line in injector.logs)


def test_poison_rules_non_string_text_is_normalized():
    injector = _Injector(count=1, text=None)

    result = injector._inject_poison_avoidance_rules("玄幻")

    assert result == ""


def test_platform_strategy_ignores_bad_genre():
    injector = _Injector()
    assert "起点中文网策略" in injector._inject_platform_strategy(None)


def test_learned_knowledge_bad_genre_does_not_crash(tmp_path, monkeypatch):
    import sqlite3

    db = tmp_path / "knowledge_base.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE knowledge (topic TEXT, content TEXT, tags TEXT, source TEXT, confidence REAL, version INTEGER, retrieved_at TEXT)")
        conn.execute("INSERT INTO knowledge VALUES ('t','c','','s',0.9,1,'')")
    monkeypatch.setattr("core.paths.KNOWLEDGE_BASE_DIR", str(tmp_path))
    injector = _Injector()
    injector._ilk_format_and_audit = lambda rows, genre, text: text + "知识"

    assert "知识" in injector._inject_learned_knowledge(None)
