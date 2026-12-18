"""模型输出中的导演备注不得进入候选正文、hash 或质检。"""
from __future__ import annotations


def test_ghc_call_llm_strips_complete_and_unclosed_director_note(monkeypatch):
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    class Generator(ChapterGenerationPipelineMixin):
        def _log(self, *args, **kwargs):
            pass

        def _ghc_call_model_with_dynamic_options(self, *args, **kwargs):
            return "<director_note>张力85；节奏控制</director_note>\n\n她核对编号并发现时间矛盾。"

    generator = Generator()
    result = generator._ghc_call_llm(3, {}, "prompt", False)
    assert result["content"].startswith("她核对编号")
    assert "director_note" not in result["content"]

    monkeypatch.setattr(
        generator, "_ghc_call_model_with_dynamic_options",
        lambda *args, **kwargs: "<director_note>未闭合推演\n正文不应保留",
    )
    result = generator._ghc_call_llm(3, {}, "prompt", False)
    assert result["content"] == ""


def test_real_attempt16_director_note_is_removed_from_prose_view():
    import json
    from pathlib import Path

    from core.chapter_prose_view import prose_without_production_notes

    path = Path("test_output/opening_arc_8ch_20261209/run_018/evidence/model_calls/call_0634.json")
    if not path.exists():
        return
    content = json.loads(path.read_text(encoding="utf-8")).get("content") or ""
    cleaned = prose_without_production_notes(content)
    assert not cleaned.startswith("<director_note")
    assert "张力 85" not in cleaned
    assert "培养皿" in cleaned
