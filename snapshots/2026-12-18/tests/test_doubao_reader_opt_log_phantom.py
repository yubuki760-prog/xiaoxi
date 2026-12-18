"""红相测试：core/reader_experience_optimizer.py 臆造符号 self._log（问题台账 #10）。

问题概述：ReaderExperienceOptimizer（无基类、__init__ 仅设 _version/_module_name、
全库无注入点）从未定义 _log，但 4 处调用：
- 1110 行 generate_optimization_suggestions 主流程（慢节奏/日常题材分支，无 try 包裹）→ 直接抛 AttributeError；
- 493/987/1558 行在 except 分支内调用（except 内异常不受同一 try 保护）→ 掩盖原异常并向上传播。

红相断言：真实调用 generate_optimization_suggestions（genre="日常" 触发慢节奏分支）
应正常返回列表而不抛异常。未修复时该测试必然 FAILED（AttributeError: _log）。
"""
from core.reader_experience_optimizer import ReaderExperienceOptimizer


def test_generate_optimization_suggestions_slow_pacing_no_crash(monkeypatch):
    # conftest 联网约定：GenreAwareness.normalize 对未知题材"日常"会经
    # core.config.call_ollama_safe 走真实 LLM 网络请求，必须打桩（LLM 不许真调）。
    # 返回 None 等价于 LLM 不可达，与断言验证的 self._log 崩溃路径无关。
    monkeypatch.setattr("core.config.call_ollama_safe", lambda *a, **k: None)

    optimizer = ReaderExperienceOptimizer()

    content = "这是一个测试内容，句子结构保持简单。"
    metrics = optimizer.analyze_readability(content, genre="日常")

    # genre="日常" 命中慢节奏关键词 → 1110 行 self._log 无定义则 AttributeError
    suggestions = optimizer.generate_optimization_suggestions(content, metrics, genre="日常")
    assert isinstance(suggestions, list), "generate_optimization_suggestions 应返回列表而不崩溃"
