"""写作上下文 KRI 语义研究与关键词回退的去重接线。"""

from __future__ import annotations


def _kri_test_builder():
    from core.context_builder import ContextBuilder

    builder = object.__new__(ContextBuilder)
    builder.logs = []
    builder._log = lambda message, **kwargs: builder.logs.append((message, kwargs))
    return builder


def test_kri_falls_back_when_semantic_returns_without_injection(monkeypatch) -> None:
    import core.knowledge_gap_researcher as researcher
    import core.semantic_knowledge_analyzer as semantic

    calls = []

    def semantic_stub(**kwargs):
        calls.append("semantic")
        return kwargs["context"]

    def keyword_stub(**kwargs):
        calls.append("keyword")
        kwargs["context"]["_research_injected"] = True
        kwargs["context"]["_research_topics"] = ["明代官制"]
        return kwargs["context"]

    monkeypatch.setattr(semantic, "inject_semantic_knowledge", semantic_stub)
    monkeypatch.setattr(researcher, "inject_research_knowledge", keyword_stub)
    builder = _kri_test_builder()
    plan = {"enable_external_fact_research": True}
    context, injected = builder._kri_inject_engines({}, plan, "", None, False)
    assert calls == ["semantic", "keyword"]
    assert injected is True and context["_research_injected"] is True


def test_kri_does_not_repeat_keyword_research_after_semantic_injection(monkeypatch) -> None:
    import core.knowledge_gap_researcher as researcher
    import core.semantic_knowledge_analyzer as semantic

    calls = []

    def semantic_stub(**kwargs):
        calls.append("semantic")
        kwargs["context"]["_research_injected"] = True
        return kwargs["context"]

    monkeypatch.setattr(semantic, "inject_semantic_knowledge", semantic_stub)
    monkeypatch.setattr(
        researcher, "inject_research_knowledge",
        lambda **kwargs: calls.append("keyword") or kwargs["context"],
    )
    builder = _kri_test_builder()
    plan = {"enable_external_fact_research": True}
    _, injected = builder._kri_inject_engines({}, plan, "", None, False)
    assert calls == ["semantic"] and injected is True


def test_kri_keyword_fallback_after_semantic_exception_keeps_warning(monkeypatch) -> None:
    import core.knowledge_gap_researcher as researcher
    import core.semantic_knowledge_analyzer as semantic

    def semantic_stub(**kwargs):
        kwargs["context"]["_semantic_analysis_completed"] = True
        raise RuntimeError("research failed after analysis")

    def keyword_stub(**kwargs):
        kwargs["context"]["_research_injected"] = True
        return kwargs["context"]

    monkeypatch.setattr(semantic, "inject_semantic_knowledge", semantic_stub)
    monkeypatch.setattr(researcher, "inject_research_knowledge", keyword_stub)
    builder = _kri_test_builder()
    plan = {"enable_external_fact_research": True}
    _, injected = builder._kri_inject_engines({}, plan, "", None, False)
    assert injected is True
    assert any("语义分析引擎失败" in message for message, _ in builder.logs)


def test_kri_successful_empty_semantic_analysis_skips_keyword_research(monkeypatch) -> None:
    import core.knowledge_gap_researcher as researcher
    import core.semantic_knowledge_analyzer as semantic

    def semantic_stub(**kwargs):
        kwargs["context"]["_semantic_analysis_completed"] = True
        kwargs["context"]["_semantic_gap_topics"] = []
        return kwargs["context"]

    monkeypatch.setattr(semantic, "inject_semantic_knowledge", semantic_stub)
    monkeypatch.setattr(
        researcher, "inject_research_knowledge",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("无必要时不应重复研究")),
    )
    builder = _kri_test_builder()
    plan = {"enable_external_fact_research": True}
    context, injected = builder._kri_inject_engines({}, plan, "", None, False)
    assert injected is False
    assert context["_semantic_analysis_completed"] is True
