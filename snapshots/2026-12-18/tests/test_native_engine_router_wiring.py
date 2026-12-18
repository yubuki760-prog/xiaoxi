"""GI-c094de: NativeEngineRouter 真实业务入口接线回归（保守软提示语义）。

覆盖三面：①装配（component_map/NullObjectFactory）；②业务入口（_ask_ai_intent_analyze
把 router.route() 软提示写入 intent_context["engine_routing"]）；③提示词消费
（intent_analyzer._engine_routing_context 渲染进分类 prompt）。
保守默认语义：路由失败/异常 → recommended_engine="default" 显式告警，不阻塞；
hint 缺失/为空 → 渲染空串，prompt 与现状逐字节一致（A5 契约同款）。
合规断言：引擎 ID 不得出现 Ollama 命名（零 Ollama 路由/回落硬规则）。
"""
import inspect
import unittest

import core.ai_controller_component_init_mixin as init_mixin
from core.ai_controller_routing_helpers import _ask_ai_intent_analyze
from core.native_engine_router import engine_route_soft_hint as _engine_route_soft_hint
from core.intent_analyzer import _engine_routing_context
from core.native_engine_router import NativeEngineRouter
from core.null_objects import DummyNativeEngineRouter, NullObjectFactory


class _FakeIntentAnalyzer:
    def __init__(self):
        self.contexts = []

    def analyze_intent(self, user_prompt, context=None):
        self.contexts.append(context)
        return {"primary_intent": "chat", "confidence": 0.9, "extracted_params": {}}


class _FakeController:
    def __init__(self, router):
        self.engine_router = router
        self.intent_analyzer = _FakeIntentAnalyzer()
        self.logs = []
        self._route_trace = None

    def _log(self, msg, level="INFO"):
        self.logs.append((level, str(msg)))

    def _intent_orchestrate(self, prompt):
        return None

    def calibrate_intent(self, user_prompt, intent_result, intent_context):
        return None


class _RaisingRouter:
    def route(self, prompt, **kwargs):
        raise RuntimeError("router boom")


class TestNativeEngineRouterWiring(unittest.TestCase):
    def test_component_map_registers_engine_router(self):
        source = inspect.getsource(init_mixin)
        self.assertIn(
            '("engine_router", "NativeEngineRouter", "DummyNativeEngineRouter")',
            source,
        )
        self.assertIn("NativeEngineRouter", NullObjectFactory._REGISTRY)

    def test_intent_analyze_passes_engine_routing_hint(self):
        fake = _FakeController(NativeEngineRouter())
        intent_context = {}
        result = _ask_ai_intent_analyze(fake, "帮我诊断启动报错", intent_context, "")
        self.assertEqual(result.get("primary_intent"), "chat")
        hint = intent_context.get("engine_routing")
        self.assertIsInstance(hint, dict)
        self.assertEqual(hint.get("recommended_engine"), "native")
        self.assertGreater(float(hint.get("confidence", 0)), 0)
        self.assertIs(fake.intent_analyzer.contexts[0], intent_context)

    def test_engine_route_failure_falls_back_default(self):
        fake = _FakeController(_RaisingRouter())
        intent_context = {}
        result = _ask_ai_intent_analyze(fake, "帮我诊断启动报错", intent_context, "")
        self.assertEqual(result.get("primary_intent"), "chat")
        hint = intent_context.get("engine_routing")
        self.assertEqual(hint.get("recommended_engine"), "default")
        self.assertTrue(any(level == "WARN" for level, _ in fake.logs))

    def test_engine_route_soft_hint_survives_missing_router(self):
        fake = _FakeController(None)
        hint = _engine_route_soft_hint(fake, "任意输入")
        self.assertEqual(hint.get("recommended_engine"), "default")

    def test_dummy_router_routes_llm_without_ollama_naming(self):
        result = DummyNativeEngineRouter().route("写一章小说")
        self.assertEqual(result.get("recommended_engine"), "llm")
        self.assertEqual(result.get("fallback"), "llm")
        self.assertNotIn("llm_ollama", NativeEngineRouter.ENGINE_REGISTRY)
        self.assertIn("llm", NativeEngineRouter.ENGINE_REGISTRY)

    def test_engine_routing_context_omitted_is_empty(self):
        self.assertEqual(_engine_routing_context(None), "")
        self.assertEqual(_engine_routing_context({}), "")
        self.assertEqual(_engine_routing_context({"engine_routing": {}}), "")

    def test_engine_routing_context_renders_engine_line(self):
        ctx = {
            "engine_routing": {
                "recommended_engine": "native",
                "confidence": 88.0,
                "reason": "匹配诊断类关键词",
            }
        }
        rendered = _engine_routing_context(ctx)
        self.assertIn("建议引擎=native", rendered)
        self.assertIn("88", rendered)


if __name__ == "__main__":
    unittest.main()
