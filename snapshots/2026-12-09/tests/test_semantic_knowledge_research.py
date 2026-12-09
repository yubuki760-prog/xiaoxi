"""语义知识缺口分析、多轮去重与研究失败真实性契约。"""

from __future__ import annotations


def test_context_skips_automatic_fiction_research_unless_explicit(monkeypatch):
    from core.context_builder import ContextBuilder

    host = object.__new__(ContextBuilder)
    calls = []
    host._log = lambda *args, **kwargs: None
    monkeypatch.setattr(
        "core.semantic_knowledge_analyzer.inject_semantic_knowledge",
        lambda **kwargs: calls.append("semantic") or kwargs["context"],
    )
    monkeypatch.setattr(
        "core.knowledge_gap_researcher.inject_research_knowledge",
        lambda **kwargs: calls.append("keyword") or kwargs["context"],
    )
    context = {}
    out, injected = host._kri_inject_engines(context, {"genre": "近未来悬疑"}, "", {}, False)
    assert out is context and injected is False and calls == []
    assert context["_research_skipped"] == "not_requested"

    plan = {"enable_external_fact_research": True}
    context["_semantic_analysis_completed"] = True
    context["_semantic_gap_topics"] = []
    host._kri_inject_engines(context, plan, "", {}, False)
    assert calls == ["semantic"]


def test_locked_supplement_boundary_skips_fiction_lore_completion(monkeypatch, tmp_path):
    from core.lore_gap_analyzer import LoreGapAnalyzer

    analyzer = LoreGapAnalyzer(str(tmp_path), {
        "allow_assistant_supplement": False,
        "generation_policy": {"allow_assistant_supplement": False},
    }, cache_enabled=False)
    calls = []
    monkeypatch.setattr(
        analyzer, "_generate_lore_completions",
        lambda *args: calls.append(args) or "擅自补全的人物背景",
    )
    outline = "【人物设定：沈砚秋】\n旧物修复师。\n【场景设定：维修摊】\n雨夜巷弄。"
    assert analyzer.analyze_and_fill(outline, "") == ""
    assert calls == []


def test_semantic_analysis_uses_real_gap_research(monkeypatch):
    import core.config as config
    import core.knowledge_gap_researcher as researcher
    from core.semantic_knowledge_analyzer import inject_semantic_knowledge

    monkeypatch.setattr(config, "call_ollama_json", lambda **kwargs: {
        "success": True,
        "content": {"gaps": [{
            "topic": "明代驿站制度",
            "description": "加急公文与驿站换乘的真实流程",
            "gap_type": "historical",
            "urgency": 0.9,
            "keywords": ["驿站", "公文"],
        }]},
    })
    monkeypatch.setattr(
        researcher.KnowledgeGapResearcher, "research_and_fill_gaps",
        lambda self, gaps: {
            gaps[0].topic: researcher.KnowledgePacket(
                topic=gaps[0].topic, summary="真实研究摘要", details=["驿站换乘需要核验勘合。"],
            ),
        },
    )
    context = {}
    result = inject_semantic_knowledge(context, {"genre": "历史"}, "本章送加急公文", depth=1)
    assert result is context
    assert result["_research_injected"] is True
    assert result["_research_topics"] == ["明代驿站制度"]
    assert "真实研究摘要" in result["research_knowledge"]


def test_semantic_no_gap_clears_stale_empty_marker(monkeypatch):
    import core.config as config
    import core.knowledge_gap_researcher as researcher
    from core.semantic_knowledge_analyzer import inject_semantic_knowledge

    monkeypatch.setattr(config, "call_ollama_json", lambda **kwargs: {
        "success": True, "content": {"gaps": []},
    })
    monkeypatch.setattr(
        researcher, "inject_research_knowledge",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("不应再次关键词研究")),
    )
    context = {"_semantic_research_empty": True}
    result = inject_semantic_knowledge(context, {}, "纯对话", depth=1)
    assert result is context
    assert "_semantic_research_empty" not in context
    assert result["_semantic_analysis_completed"] is True
    assert result.get("_research_injected", False) is False


def test_semantic_invalid_response_is_not_marked_complete(monkeypatch):
    import core.config as config
    from core.semantic_knowledge_analyzer import inject_semantic_knowledge

    monkeypatch.setattr(config, "call_ollama_json", lambda **kwargs: {
        "success": False, "error": "invalid JSON",
    })
    context = {"_semantic_analysis_completed": True}
    try:
        inject_semantic_knowledge(context, {}, "", depth=1)
    except RuntimeError as exc:
        assert "invalid JSON" in str(exc)
    else:
        raise AssertionError("失败响应不得伪装为语义分析成功")
    assert "_semantic_analysis_completed" not in context


def test_semantic_depth_deduplicates_topics_and_filters_low_urgency(monkeypatch):
    import core.config as config
    import core.knowledge_gap_researcher as researcher
    from core.semantic_knowledge_analyzer import inject_semantic_knowledge

    responses = [
        {"success": True, "content": {"gaps": [
            {"topic": "明代驿站", "description": "真实流程", "urgency": 0.9},
            {"topic": "虚构角色心情", "description": "无需查证", "urgency": 0.1},
            {"topic": "", "description": "非法主题"},
        ]}},
        {"success": True, "content": {"gaps": [
            {"topic": "明代驿站", "description": "重复主题", "urgency": 0.9},
            {"topic": "明代勘合", "description": "通关凭证", "urgency": 0.8},
        ]}},
    ]
    monkeypatch.setattr(config, "call_ollama_json", lambda **kwargs: responses.pop(0))
    researched = []
    monkeypatch.setattr(
        researcher.KnowledgeGapResearcher, "research_and_fill_gaps",
        lambda self, gaps: researched.extend(gap.topic for gap in gaps) or {},
    )
    context = {}
    inject_semantic_knowledge(context, {}, "历史章节", depth=2)
    assert researched == ["明代驿站", "明代勘合"]
    assert context["_semantic_gap_topics"] == ["明代驿站", "明代勘合"]
    assert context["_semantic_research_empty"] is True


def test_llm_research_failure_text_is_not_knowledge(monkeypatch):
    import core.config as config
    from core.knowledge_gap_researcher import KnowledgeGap, KnowledgeGapResearcher

    monkeypatch.setattr(config, "call_ollama_safe", lambda *args, **kwargs: {
        "success": False,
        "content": "模型加载失败" * 30,
        "error": "model unavailable",
    })
    researcher = object.__new__(KnowledgeGapResearcher)
    researcher.log_callback = None
    gap = KnowledgeGap("明代驿站", "真实流程", "historical", 0.9, 0.0)
    assert researcher._llm_reasoning(gap) == []
