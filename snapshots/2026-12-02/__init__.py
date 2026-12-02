"""E4 五工序管道（xPipeline）—— 全项目网络出口的唯一内脏。

工序顺序：约束注入 -> 参数映射 -> 自适应决策 -> 传输(经韧性层) -> 回执解析。
引擎无关：管道只依赖 BaseProvider 接口，不 import 任何具体 Provider；
韧性层是 OOM 降级汇点 config._apply_oom_fallback 的唯一调用者。
"""
from core.xiaoxi_engine.pipeline.facade import EngineFacade, get_engine_facade

__all__ = ["EngineFacade", "get_engine_facade"]
