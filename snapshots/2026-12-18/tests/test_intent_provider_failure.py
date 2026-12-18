"""Provider 配置/连接失败必须显式可见，不得伪装成用户表达歧义。"""
from __future__ import annotations

from core.intent_analyzer import IntentAnalyzer, _ai_classify_rule_llm
from core.xiaoxi_engine.base import ProviderError


class _Rules:
    def classify(self, *_args, **_kwargs):
        return {"chat": 1.0}


class _BrokenLLM:
    def classify(self, *_args, **_kwargs):
        raise ProviderError("OPENAI_API_KEY 未配置")


def test_provider_error_is_recorded_without_blocking_rule_fallback():
    analyzer = IntentAnalyzer()
    analyzer.rule_based_classifier = _Rules()
    analyzer.llm_classifier = _BrokenLLM()

    rules, llm, params, provider_error = _ai_classify_rule_llm(
        analyzer, "你好", {}, "idle", ["chat"],
    )

    assert rules == {"chat": 1.0}
    assert llm == {} and params == {}
    assert provider_error == "OPENAI_API_KEY 未配置"


def test_analyze_result_exposes_provider_notice():
    analyzer = IntentAnalyzer()
    analyzer.rule_based_classifier = _Rules()
    analyzer.llm_classifier = _BrokenLLM()
    analyzer.fewshot_classifier = None

    result = analyzer.analyze_intent("你好", {"system_state": "no_project"})

    assert result["provider_error"] == "OPENAI_API_KEY 未配置"
    assert "模型服务暂不可用" in result["provider_notice"]
    assert "OPENAI_API_KEY 未配置" in result["clarification_message"]
