"""红相测试：ai_self_upgrade_engine.py:831 臆造属性 _anomaly_history（豆包问题台账 #4）。

问题概述：run() 的股票模块状态报告块访问 self._stock_anomaly_detector._anomaly_history，
但 StockAnomalyDetector 的真实属性名为 _history（868 行初始化 List[AnomalyHistoryEntry]），
全文件仅 47 行常量 ANOMALY_HISTORY_PATH 含该拼写，无 _anomaly_history 属性。
每次执行该块必然 AttributeError，被 810-835 行 try/except 静默吞掉，
导致 anomaly_detector 报告项永远缺失。

红相断言：最小 run() 场景（注入真实 StockAnomalyDetector，隔离台账 #2 的
_confidence_records 先抛错问题）生成的 stock_modules_status 必须包含
anomaly_detector 且含 total_anomalies 字段。未修复时该字段缺失
（AttributeError 被吞），断言必然 FAILED。
"""
import tempfile
from pathlib import Path

from core.ai_self_upgrade_engine import AISelfUpgradeEngine
from core.stock_anomaly_detector import StockAnomalyDetector


def test_run_stock_status_includes_anomaly_detector():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        engine = AISelfUpgradeEngine(
            project_root=root,
            log_callback=lambda msg, level="INFO": None,
            llm_advisor=lambda ctx: {"summary": "s", "patches": []},
            validation_runner=lambda root, patches: {"success": True},
        )
        # 注入真实实例，确保 stock 状态报告块（810-835 行）被触发
        engine._stock_anomaly_detector = StockAnomalyDetector()
        # 隔离台账 #2（_confidence_records 在同一 try 块内先抛错会中断本分支执行）
        engine._stock_confidence_engine = None

        report = engine.run(apply_patches=False, user_requirement="")

        status = report.get("stock_modules_status", {})
        detector_status = status.get("anomaly_detector")
        assert detector_status is not None, (
            "anomaly_detector 报告项缺失：831 行访问臆造属性 _anomaly_history "
            "（真实属性名为 _history）触发 AttributeError 被静默吞掉"
        )
        assert "total_anomalies" in detector_status
