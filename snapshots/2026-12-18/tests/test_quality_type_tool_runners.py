"""ty/pyrefly 必须区分“合法零诊断”和“成功退出但结果结构损坏”。"""
from __future__ import annotations

import subprocess
import sys
from typing import Any

import pytest

from tools import quality_type_tool_runners as runners


class _Scan:
    def __init__(self, stdout: str) -> None:
        self.proc = subprocess.CompletedProcess(["tool"], 0, stdout=stdout, stderr="")

    def _script_exe(self, name: str) -> str:
        return sys.executable

    def _python_exe(self) -> str:
        return sys.executable

    def _tool_cfg(self, cfg: dict[str, Any], name: str) -> dict[str, Any]:
        return {}

    def _run(self, cmd: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
        return self.proc

    def _first_json(self, text: str, default: str) -> str:
        return text

    def _rel(self, path: str) -> str:
        return path

    def _looks_unavailable(self, proc: Any) -> None:
        return None

    def _finalize(self, tool: str, records: list[dict[str, Any]], by_code: Any,
                  counts: Any, max_items: int) -> dict[str, Any]:
        return {"tool": tool, "available": True, "total": len(records), "items": records}


def _cfg() -> dict[str, Any]:
    return {"scan": {"max_items": 100}}


@pytest.mark.parametrize("payload", ["{}", "null", '"unexpected"'])
def test_ty_rejects_non_list_payload(payload):
    result = runners.run_ty(_Scan(payload), _cfg(), ["core/a.py"])

    assert result["available"] is False
    assert "结构非法" in result["error"]


@pytest.mark.parametrize("payload", ["[]", "{}"])
def test_pyrefly_accepts_documented_container_shapes(payload):
    result = runners.run_pyrefly(_Scan(payload), _cfg(), ["core/a.py"])

    assert result["available"] is True
    assert result["total"] == 0


def test_pyrefly_rejects_list_with_non_object_records():
    result = runners.run_pyrefly(_Scan('[null, "bad"]'), _cfg(), ["core/a.py"])

    assert result["available"] is False
    assert "结构非法" in result["error"]


def test_ty_accepts_empty_list_as_no_findings():
    result = runners.run_ty(_Scan("[]"), _cfg(), ["core/a.py"])

    assert result["available"] is True
    assert result["total"] == 0
