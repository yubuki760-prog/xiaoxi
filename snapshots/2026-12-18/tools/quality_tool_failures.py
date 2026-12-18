"""质量工具异常退出但无可解析诊断时的 fail-closed 结果。"""
from __future__ import annotations

from typing import Any


def failed_without_diagnostics(tool: str, proc: Any) -> dict[str, Any] | None:
    """非零退出且没有诊断记录时返回不可用结果；成功退出返回 None。"""
    if proc.returncode == 0:
        return None
    detail = ((proc.stderr or proc.stdout or "").strip()[-500:])
    message = detail or f"{tool} 退出码 {proc.returncode} 且没有可解析诊断"
    return {
        "tool": tool,
        "available": False,
        "error": message,
        "returncode": proc.returncode,
    }
