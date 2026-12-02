"""EngineFacade —— 五工序管道门面（E4：全项目网络出口的唯一内脏）。

收口架构（最根源接入）：
    config._call_ollama_safe_original（薄壳）
        -> get_engine_facade().chat(...)
        -> 约束注入 -> 参数映射 -> Provider 传输 -> 回执解析

兼容红线（逐条对应旧版 config._call_ollama_safe_original L654-796）：
- 返回契约 {success, content, error, raw} 与旧版逐键一致（334 调用点零改动）；
- raw 附加 pipeline_trace（raw["xiaoxi_pipeline"]）——全项目 raw 消费仅 3 处且均防御式，已核实安全；
- 每工序 try-except 只包自身、记 trace 不吞错；UnknownProviderError / ProviderError
  显式上抛（打地鼠禁止：绝不静默回落 Ollama）；
- compat_20261012 兼容路由（compat_router）：进程内 GGUF 加载能力缺失时，经
  开关 LOCAL_GGUF_COMPAT_ROUTE + WARN 日志 + trace 留痕 + GUI 可见四重显式标注
  路由到 Ollama 进程外推理——属显式降级自适应，与「静默回落」严格区分；
  路由不成立时维持原显式报错，不包装正常路径。
- 约束注入/参数映射失败不阻断主流程（对等原实现 except: pass 豁免语义），只记 trace。
"""
import threading
from typing import Any

from .constraint_injector import inject_constraints
from .param_mapper import to_ollama_options
from .response_parser import parse_result


class EngineFacade:
    """引擎门面：编排四道工序（自适应决策层 Task 7 接入，当前不干预传输）。"""

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 32000,
        timeout: int | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """执行五工序管道，返回旧版契约 {success, content, error, raw}。"""
        trace: list[dict[str, Any]] = []

        # ── 工序1 约束注入（UserConstraintLedger -> system 最前方，最根源注入）──
        constraint_block, user_message_block = self._load_ledger_blocks(trace)
        try:
            messages = inject_constraints(
                messages, constraint_block, user_message_block
            )
            trace.append({"stage": "constraint_inject", "status": "ok"})
        except Exception as exc:  # 仅包本工序：注入失败不阻断生成（原 except: pass 语义）
            trace.append({"stage": "constraint_inject",
                          "status": "error", "error": str(exc)})

        # ── 工序2 参数映射（统一参数 -> Provider 传输参数的唯一换算点）──
        user_options = kwargs.pop("options", None)
        try:
            from core import config as _cfg
            options = to_ollama_options(
                temperature=temperature,
                max_tokens=max_tokens,
                user_options=user_options,
                threads=int(getattr(_cfg, "OLLAMA_MAX_THREADS", 0) or 0),
            )
            trace.append({"stage": "param_map", "status": "ok"})
        except Exception as exc:  # 仅包本工序：纯函数失败也不阻断（Provider 会自建 base）
            options = user_options if isinstance(user_options, dict) else {}
            trace.append({"stage": "param_map",
                          "status": "error", "error": str(exc)})

        # ── 工序3 传输（经 Provider；配置类错误显式上抛，不吞错）──
        result = self._transport(
            messages, model, temperature, max_tokens, timeout, options, kwargs, trace
        )

        # ── 工序4 回执解析（规范化契约 + 附加 pipeline trace）──
        return parse_result(result, trace)

    @staticmethod
    def _send(provider, messages, model, temperature, max_tokens, timeout,
              options, kwargs, trace, stage: str = "transport") -> dict[str, Any]:
        """单次 Provider 传输：异常显式上抛（不吞），trace 记成败。"""
        try:
            result = provider.chat(
                messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                options=options,
                extra=kwargs,  # 五参 format/num_predict/temperature/top_p/stop 由 Provider 提取
            )
        except Exception:
            trace.append({"stage": stage, "status": "error"})
            raise  # 不吞：ProviderError（缺 API Key 等）必须显式失败
        trace.append({"stage": stage,
                      "status": "ok" if isinstance(result, dict)
                      and result.get("success") else "fail"})
        return result

    @staticmethod
    def _transport(messages, model, temperature, max_tokens, timeout,
                   options, kwargs, trace) -> dict[str, Any]:
        """工序3 单点：兼容路由生效改走 Ollama；进程内能力缺失时决策一次并重发一次。

        compat_20261012 兼容路由（compat_router）：开关可控 + WARN 日志 +
        trace 留痕 + GUI 可见 = 显式降级，非静默回落；路由不成立维持原显式报错。
        """
        from core.xiaoxi_engine import compat_router
        from core.xiaoxi_engine.registry import get_provider

        override = compat_router.effective_override()
        if override:
            trace.append({"stage": "compat_route", "status": "active",
                          "model": override["model"]})
            return EngineFacade._send(
                get_provider(override["provider"]), messages, override["model"],
                temperature, max_tokens, timeout, options, kwargs, trace,
            )
        result = EngineFacade._send(
            get_provider(None), messages, model,  # 未知 LLM_PROVIDER -> UnknownProviderError 显式上抛
            temperature, max_tokens, timeout, options, kwargs, trace,
        )
        if isinstance(result, dict) and result.get("capability_miss"):
            override = compat_router.note_capability_miss()
            if override:
                trace.append({"stage": "compat_route", "status": "activated",
                              "model": override["model"]})
                result = EngineFacade._send(
                    get_provider(override["provider"]), messages, override["model"],
                    temperature, max_tokens, timeout, options, kwargs, trace,
                    stage="transport_reroute",
                )
        return result

    @staticmethod
    def _load_ledger_blocks(trace: list[dict[str, Any]]) -> tuple[str, str]:
        """从 UserConstraintLedger 取双块（对等原 L670-676；失败置空不阻断）。"""
        try:
            from core.user_constraint_ledger import get_constraint_ledger
            ledger = get_constraint_ledger()
            constraint_block = ledger.build_constraint_block()
            user_message_block = ledger.build_user_message_block()
            # str(x or "")：None/空值绝不渲染成字面量 "None" 进 system prompt（生成质量红线）
            return str(constraint_block or ""), str(user_message_block or "")
        except Exception as exc:  # 豁免②:依赖缺失=功能降级（原实现 except: pass）
            trace.append({"stage": "ledger",
                          "status": "error", "error": str(exc)})
            return "", ""


_FACADE: EngineFacade = None  # type: ignore[assignment]
_FACADE_LOCK = threading.Lock()


def get_engine_facade() -> EngineFacade:
    """门面单例工厂（线程安全双检锁）。"""
    global _FACADE
    if _FACADE is None:
        with _FACADE_LOCK:
            if _FACADE is None:
                _FACADE = EngineFacade()
    return _FACADE
