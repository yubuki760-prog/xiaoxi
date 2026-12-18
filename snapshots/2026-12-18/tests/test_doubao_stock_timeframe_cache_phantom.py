"""红相测试：ai_self_upgrade_engine.py:826 臆造属性 _cache（豆包问题台账 #3）。

问题概述：run() 的股票模块状态报告块访问 self._stock_timeframe_analyzer._cache，
但 StockMultiTimeframeAnalyzer 的真实属性名为 _analysis_cache（434 行初始化），
全文件无 self._cache 定义。每次执行该块必然 AttributeError，被 810-835 行
try/except 静默吞掉，导致 multi_timeframe_analyzer 报告项永远缺失。

红相断言：最小 run() 场景（注入真实 StockMultiTimeframeAnalyzer）生成的
report["stock_modules_status"] 必须包含 multi_timeframe_analyzer 且含
cached_symbols 字段。未修复时该字段缺失（AttributeError 被吞），断言必然 FAILED。
"""
import tempfile
from pathlib import Path

from core.ai_self_upgrade_engine import AISelfUpgradeEngine
from core.stock_multi_timeframe_analyzer import StockMultiTimeframeAnalyzer


def test_run_stock_status_includes_multi_timeframe_analyzer():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        engine = AISelfUpgradeEngine(
            project_root=root,
            log_callback=lambda msg, level="INFO": None,
            llm_advisor=lambda ctx: {"summary": "s", "patches": []},
            validation_runner=lambda root, patches: {"success": True},
        )
        # 注入真实实例，确保 stock 状态报告块（810-835 行）被触发
        engine._stock_timeframe_analyzer = StockMultiTimeframeAnalyzer()
        # 隔离其它独立问题（台账 #2 的 _confidence_records、#4 的 _anomaly_history
        # 在同一 try 块内先抛错会使本测试断言的分支不执行），置 None 跳过对应 if 分支
        engine._stock_confidence_engine = None
        engine._stock_anomaly_detector = None

        report = engine.run(apply_patches=False, user_requirement="")

        status = report.get("stock_modules_status", {})
        analyzer_status = status.get("multi_timeframe_analyzer")
        assert analyzer_status is not None, (
            "multi_timeframe_analyzer 报告项缺失：826 行访问臆造属性 _cache "
            "（真实属性名为 _analysis_cache）触发 AttributeError 被静默吞掉"
        )
        assert "cached_symbols" in analyzer_status
