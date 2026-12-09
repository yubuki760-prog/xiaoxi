"""自升级配置校验与 LLM trace 的真实类型边界。"""

from core.ai_self_upgrade_engine import AISelfUpgradeEngine


def test_valid_toml_is_validated_without_fallback(tmp_path):
    engine = object.__new__(AISelfUpgradeEngine)
    engine.log_callback = lambda *args, **kwargs: None
    target = tmp_path / "config.toml"
    content = 'name = "xiaoxi"\nversion = 1\n'

    valid, message = engine._validate_config_file(target, content)

    assert valid is True, message
    assert "降级" not in message


def test_stock_status_uses_real_confidence_record_loader():
    engine = object.__new__(AISelfUpgradeEngine)
    engine.log_callback = lambda *args, **kwargs: None
    engine._file_classifier = None
    engine._stock_quality_monitor = None
    engine._stock_confidence_engine = type(
        "Confidence", (), {"_load_confidence_records": lambda self: [{}, {}]}
    )()
    engine._stock_timeframe_analyzer = None
    engine._stock_anomaly_detector = None
    report = {}

    engine._report_status_modules(report)

    assert report["stock_modules_status"]["prediction_confidence"]["total_records"] == 2


def test_trace_ignores_non_dict_raw_without_crashing():
    engine = object.__new__(AISelfUpgradeEngine)

    trace = engine._trace_from_llm_response(
        {"success": False, "raw": None, "error": "offline"},
        provider="local_gguf",
        model_name="qwen",
        cloud_model="",
    )

    assert trace["provider_detail"] == "local_gguf"
    assert trace["success"] is False
