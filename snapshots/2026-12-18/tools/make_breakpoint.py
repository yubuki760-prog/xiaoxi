#!/usr/bin/env python3
"""断点文件生成器（compat_toolset 扩展 · 工具9）。

规则（AGENTS.md 第〇节）：长任务中断必须写断点文件，换新会话从断点续跑。
本工具把「复制模板+填头部+落到正确位置」自动化，AI 中断时一条命令留痕。

体积纪律（2026-12-17）：每个任务只保留一份可续跑断点，避免按分钟生成上千个
同名连版文件、让新会话反复「找最新」。写入前把旧 latest 移到归档目录留痕。

用法：
    python tools/make_breakpoint.py <任务名> [--note "一句话进展/剩余"] [--full]
输出：test_output/断点_<任务名>_latest.md（覆盖写；旧版归档到
      test_output/archive/breakpoints/断点_<任务名>_<旧更新时间>.md）
      默认精简模板；--full 使用 breakpoint_template_full.md（正式跨会话大交接）。
"""
from __future__ import annotations

import io
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "test_output"
ARCHIVE_DIR = OUT_DIR / "archive" / "breakpoints"


def _note(argv: list[str]) -> str:
    if "--note" in argv:
        i = argv.index("--note")
        return argv[i + 1] if i + 1 < len(argv) else ""
    return ""


def _configure_output() -> None:
    import contextlib
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")


def _archive_previous(out: Path, task: str) -> Path | None:
    """把上一版 latest 移到归档目录；返回归档路径，无旧版则返回 None。"""
    if not out.is_file():
        return None
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M", time.localtime(out.stat().st_mtime))
    target = ARCHIVE_DIR / f"断点_{task}_{stamp}.md"
    seq = 1
    while target.exists():
        target = ARCHIVE_DIR / f"断点_{task}_{stamp}_{seq}.md"
        seq += 1
    out.replace(target)
    return target


def _resolve_template(argv: list[str]) -> Path | None:
    name = "breakpoint_template_full.md" if "--full" in argv else "breakpoint_template.md"
    template = PROJECT_ROOT / "tools" / "templates" / name
    return template if template.is_file() else None


def _build_header(task: str, note: str) -> str:
    return "\n".join([
        f"# 断点 · {task}",
        "",
        f"- **任务名**：{task}",
        f"- **生成时间**：{time.strftime('%Y-%m-%d %H:%M')}",
        f"- **进展/剩余**：{note or '（手填：已完成什么 / 剩什么 / 下一步第一动作）'}",
        "- **续跑入口**：本文件 + AGENTS.md 第〇节 + 未完成清单",
        "- **流程优先级**：验证时机/断点/并行登记/交付自复查以 AGENTS.md 2026-12-05 规则及《工作规则》39–44 条为准；旧交接中的重复全闸、逐阶段停等、各自登记基线等流程作废",
        "- **读法**：先读本摘要块（进展/剩余/续跑入口）；明细 rg 定位到行，禁止整读正文。",
        "",
        "---",
        "",
    ])


def main(argv: list[str]) -> int:
    _configure_output()
    usage = "用法: make_breakpoint.py <任务名> [--note \"进展/剩余\"] [--full]"
    if "--help" in argv or "-h" in argv:
        print(usage)
        return 0
    args = [a for a in argv if not a.startswith("-")]
    if not args:
        print(usage)
        return 2
    template = _resolve_template(argv)
    if template is None:
        print("FAIL 模板不存在: tools/templates/")
        return 1

    task = args[0]
    body = template.read_text(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"断点_{task}_latest.md"
    archived = _archive_previous(out, task)
    out.write_text(_build_header(task, _note(argv)) + body, encoding="utf-8")
    print(f"BREAKPOINT-OK {out.relative_to(PROJECT_ROOT)}")
    if archived:
        print(f"ARCHIVE-PREV {archived.relative_to(PROJECT_ROOT)}")
    print(f"续跑提示：新会话第一句 =「读 {out.relative_to(PROJECT_ROOT)} 从下一步第一动作继续」")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
