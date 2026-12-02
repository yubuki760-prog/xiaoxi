#!/usr/bin/env python3
"""断点文件生成器（compat_toolset 扩展 · 工具9）。

规则（AGENTS.md 第〇节）：长任务中断必须写断点文件，换新会话从断点续跑。
现状是纯手填模板（tools/templates/breakpoint_template.md）。本工具把
「复制模板+填头部+落到正确位置」自动化，AI 中断时一条命令留痕。

用法：
    python tools/make_breakpoint.py <任务名> [--note "一句话进展/剩余"]
输出：test_output/断点_<任务名>_<YYYYMMDD_HHMM>.md（模板全文 + 已填头部）
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = PROJECT_ROOT / "tools" / "templates" / "breakpoint_template.md"
OUT_DIR = PROJECT_ROOT / "test_output"


def _note(argv: list[str]) -> str:
    if "--note" in argv:
        i = argv.index("--note")
        return argv[i + 1] if i + 1 < len(argv) else ""
    return ""


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            _s.reconfigure(errors="replace")
    args = [a for a in argv if not a.startswith("-")]
    note = _note(argv)
    if not args:
        print("用法: make_breakpoint.py <任务名> [--note \"进展/剩余\"]")
        return 2
    if not TEMPLATE.is_file():
        print(f"FAIL 模板不存在: {TEMPLATE}")
        return 1

    task = args[0]
    stamp = time.strftime("%Y%m%d_%H%M")
    header = [
        f"# 断点 · {task}",
        "",
        f"- **任务名**：{task}",
        f"- **生成时间**：{time.strftime('%Y-%m-%d %H:%M')}",
        f"- **进展/剩余**：{note or '（手填：已完成什么 / 剩什么 / 下一步第一动作）'}",
        "- **续跑入口**：本文件 + AGENTS.md 第〇节 + 未完成清单",
        "",
        "---",
        "",
    ]
    body = TEMPLATE.read_text(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"断点_{task}_{stamp}.md"
    out.write_text("\n".join(header) + body, encoding="utf-8")
    print(f"BREAKPOINT-OK {out.relative_to(PROJECT_ROOT)}")
    print(f"续跑提示：新会话第一句 =「从断点继续，读 {out.name}」")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
