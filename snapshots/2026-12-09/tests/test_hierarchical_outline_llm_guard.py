"""分层大纲在 LLM 导入缺失时不得对 None 发起调用。"""
from core.hierarchical_outline_engine import HierarchicalOutlineOrchestrator


def test_chapter_batch_without_llm_returns_empty_for_existing_fallback():
    engine = HierarchicalOutlineOrchestrator()
    engine._call_ollama_json = None
    assert engine._generate_chapter_batch(
        volume_num=1,
        volume_data={},
        start_chapter=1,
        chapter_count=2,
        total_volume_chapters=2,
        params={
            "complexity_level": "low", "genre": "玄幻", "title": "测试",
            "main_character": "主角", "constraint_text": "",
        },
        previous_chapters=[],
    ) == []
