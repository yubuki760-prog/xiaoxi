"""_cli_common.py — 架构健康工具共享 CLI 辅助（arch_drift / trend_tracker 共用）。"""

import sys


def list_snapshots(snap_dir, render_row) -> None:
    """列出快照目录下的快照，逐条交给 render_row 渲染。"""
    if not snap_dir.is_dir():
        print("暂无快照")
        return
    snaps = sorted(snap_dir.glob("*.json"))
    print(f"快照目录: {snap_dir}")
    print(f"共 {len(snaps)} 个快照:\n")
    for snap in snaps:
        render_row(snap)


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
