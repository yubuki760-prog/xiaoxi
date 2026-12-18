"""_cli_common.py — 架构健康工具共享 CLI 辅助（arch_drift / trend_tracker 共用）。"""

import json
import sys
from pathlib import Path
from typing import Any


class InvalidSnapshotError(ValueError):
    """快照不可读或结构不符合列表展示契约。"""


def load_snapshot(path: Path, section: str) -> dict[str, Any]:
    """读取快照并验证根对象与指定指标区段；旧快照缺省区段按空对象兼容。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        message = f"无法读取 JSON：{exc}"
        raise InvalidSnapshotError(message) from exc
    if not isinstance(data, dict):
        message = "根节点不是 JSON 对象"
        raise InvalidSnapshotError(message)
    if not isinstance(data.get(section, {}), dict):
        message = f"{section} 不是 JSON 对象"
        raise InvalidSnapshotError(message)
    return data


def list_snapshots(snap_dir, render_row) -> None:
    """列出快照目录；单个无效快照显式跳过，不中断其余快照。"""
    if not snap_dir.is_dir():
        print("暂无快照")
        return
    snaps = sorted(snap_dir.glob("*.json"))
    print(f"快照目录: {snap_dir}")
    print(f"共 {len(snaps)} 个快照:\n")
    for snap in snaps:
        try:
            render_row(snap)
        except InvalidSnapshotError as exc:
            print(f"  {snap.stem:40s}  跳过无效快照：{exc}")


def run_cli(commands: dict, doc: str) -> None:
    """按命令行首个参数分发到 commands 中的处理函数。"""
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(doc)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd not in commands:
        print(f"未知命令: {cmd}")
        print(f"可用: {', '.join(commands)}")
        sys.exit(1)
    commands[cmd](sys.argv[2:])
