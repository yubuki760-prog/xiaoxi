"""日志导出必须报告部分失败，搜索必须跳过坏编码文件。"""
from __future__ import annotations

from core.logger import ActionLogger


def _logger(tmp_path):
    logger = object.__new__(ActionLogger)
    logger.base_log_dir = str(tmp_path)
    return logger


def test_export_marks_partial_failure(tmp_path):
    source = tmp_path / "source"
    output = tmp_path / "export"
    source.mkdir()
    (source / "good.log").write_text("ok", encoding="utf-8")
    (source / "bad.log").write_bytes(b"\xff\xfe\x00bad")
    logger = _logger(tmp_path)
    logger.get_log_files = lambda _log_type=None: [
        {"filename": "good.log", "filepath": str(source / "good.log")},
        {"filename": "bad.log", "filepath": str(source / "bad.log")},
    ]

    result = logger.export_logs(str(output))
    assert result["success"] is False
    assert len(result["exported"]) == 1
    assert result["failed"] == ["bad.log"]


def test_search_skips_bad_encoding_and_finds_good(tmp_path):
    source = tmp_path / "logs"
    source.mkdir()
    (source / "good.log").write_text("needle line", encoding="utf-8")
    (source / "bad.log").write_bytes(b"\xff\xfe\x00bad")
    logger = _logger(tmp_path)
    logger.get_log_files = lambda _log_type=None: [
        {"filename": "bad.log", "filepath": str(source / "bad.log")},
        {"filename": "good.log", "filepath": str(source / "good.log")},
    ]
    results = logger.search_logs("needle")
    assert len(results) == 1
    assert results[0]["file"] == "good.log"
